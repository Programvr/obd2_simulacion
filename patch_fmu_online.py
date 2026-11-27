r"""Reempaqueta OBDReplay.fmu para que funcione en Simulink Online.

    python patch_fmu_online.py
    python patch_fmu_online.py --out OBDReplay_online.fmu

Problema: Simulink Online corre el FMU en un contenedor Linux de
MathWorks. El FMU carga binaries/linux64/unifmu.so, que lanza
backend_grpc.py con el "python3" del contenedor — donde NO estan
instalados grpcio ni protobuf, asi que el backend nunca arranca.

Este script genera OBDReplay_online.fmu con:
  * resources/launch_linux.sh : bootstrap que (1) prueba importar
    grpc/protobuf, (2) intenta `pip install --user` si faltan,
    (3) usa wheels vendorizados en resources/vendor/ si existen,
    y finalmente ejecuta backend_grpc.py.
  * launch.toml parcheado: la entrada linux pasa a invocar ese script.

Para vendorizar (la nube de MATLAB Online no trae pip ni grpcio):
    python patch_fmu_online.py --vendor py3.13
que instala los wheels linux de grpcio+protobuf para el python3.x del
contenedor DESEMPAQUETADOS dentro del .fmu (resources/vendor/), donde
launch_linux.sh los encuentra sin pip ni red.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC_FMU = HERE / "OBDReplay.fmu"

LAUNCH_SH = """#!/usr/bin/env bash
# Bootstrap del backend UniFMU en Linux (Simulink Online).
# La nube no trae grpcio/protobuf: los instalamos o usamos los
# wheels vendorizados en resources/vendor/.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

if python3 -c "import grpc, google.protobuf" 2>/dev/null; then
    exec python3 "$DIR/backend_grpc.py"
fi

# 1) wheels vendorizados (no requieren red)
if [ -d "$DIR/vendor" ]; then
    export PYTHONPATH="$DIR/vendor:$PYTHONPATH"
    if python3 -c "import grpc, google.protobuf" 2>/dev/null; then
        exec python3 "$DIR/backend_grpc.py"
    fi
fi

# 2) pip en el usuario del contenedor (requiere red)
python3 -m pip install --user grpcio protobuf >/dev/null 2>&1 || true
exec python3 "$DIR/backend_grpc.py"
"""


def patch_launch_toml(text: str) -> str:
    lines, out = text.splitlines(), []
    for line in lines:
        if line.strip().startswith("linux"):
            out.append('linux = ["python3", "backend_grpc.py"]')
        else:
            out.append(line)
    return "\n".join(out) + "\n"


BOOTSTRAP = (
    "# --- vendor bootstrap (patch_fmu_online.py) ---\n"
    "import sys as _sys\n"
    "from pathlib import Path as _P\n"
    "_v = _P(__file__).resolve().parent / 'vendor'\n"
    "if _v.is_dir() and str(_v) not in _sys.path:\n"
    "    _sys.path.insert(0, str(_v))\n"
    "# ----------------------------------------------\n")


def patch_backend_py(res: Path) -> None:
    """Inyecta vendor/ en sys.path al inicio de backend_grpc.py.

    Asi el backend encuentra grpcio/protobuf vendorizados sin bash,
    sin launch_linux.sh y sin PYTHONPATH del entorno."""
    p = res / "backend_grpc.py"
    src = p.read_text(encoding="utf-8")
    if "vendor bootstrap" in src:
        return
    p.write_text(BOOTSTRAP + src, encoding="utf-8")


def vendor_wheels(target: Path, py_version: str) -> None:
    """Instala grpcio+protobuf (wheels linux) DESEMPAQUETADOS en target/.

    `pip install --target` y no `pip download`: los .whl sueltos no
    sirven porque Python no carga .so desde dentro de un zip; aqui
    quedan extraidos y resources/vendor/ entra al PYTHONPATH."""
    pyv = py_version.lstrip("py")
    abi = "cp" + pyv.replace(".", "")
    subprocess.check_call([
        sys.executable, "-m", "pip", "install",
        "grpcio", "protobuf",
        "--target", str(target),
        "--platform", "manylinux2014_x86_64",
        "--python-version", pyv,
        "--implementation", "cp",
        "--abi", abi,
        "--only-binary=:all:",
    ])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path,
                    default=HERE / "OBDReplay_online.fmu")
    ap.add_argument("--vendor", default=None,
                    help='ej. "py3.11": empaqueta wheels linux de '
                         "grpcio+protobuf en resources/vendor/")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        with zipfile.ZipFile(SRC_FMU) as z:
            z.extractall(td)

        res = td / "resources"
        (res / "launch_linux.sh").write_text(LAUNCH_SH, encoding="utf-8",
                                             newline="\n")

        toml = res / "launch.toml"
        toml.write_text(patch_launch_toml(toml.read_text("utf-8")),
                        encoding="utf-8")
        patch_backend_py(res)

        if args.vendor:
            vendor_wheels(res / "vendor", args.vendor)

        with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(td.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(td).as_posix())

    print(f"OK: {args.out}")


if __name__ == "__main__":
    main()
