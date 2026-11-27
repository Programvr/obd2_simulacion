r"""Construye OBDReplay.fmu (FMI 2.0 Co-Simulation, backend UniFMU+Python).

Solo empaqueta datos ya capturados por captura_datos_mazda_bt50 — no se
conecta a MongoDB ni genera datos por sí mismo.

Uso:
    python build_fmu.py                    # fuente: espejo local del capturador
    python build_fmu.py --source local --local otra\ruta\readings_local.jsonl
    python build_fmu.py --source csv --csv ruta\a\obd_*.csv

El .fmu queda junto a este script. Para ejecutarlo (Simulink, fmpy, etc.)
la máquina necesita el mismo Python que figura en resources/launch.toml
con grpcio+protobuf instalados. No requiere compilador ni codegen.
"""

import argparse
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from data_sources import (csv_columns, from_jsonl,
                          write_wide_csv)

HERE = Path(__file__).resolve().parent
FMU_DIR = HERE / "fmu_work" / "obd_replay"
RES = FMU_DIR / "resources"
OUT_FMU = HERE / "OBDReplay.fmu"
DATA_DIR = HERE / "data"

# Espejo local del capturador: cada lectura capturada se escribe aquí
# (con o sin internet) — copia local completa de la colección de Mongo.
DEFAULT_JSONL = (Path(r"C:\Repositorio_code\captura_datos_mazda_bt50")
                 / "data" / "readings_local.jsonl")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Genera OBDReplay.fmu desde los datos capturados.")
    p.add_argument("--source", choices=["local", "csv"],
                   default="local",
                   help="origen de los datos (default: local)")
    p.add_argument("--csv", type=Path, default=None,
                   help="ruta al CSV ancho (con --source csv)")
    p.add_argument("--local", type=Path, default=DEFAULT_JSONL,
                   help="ruta al readings_local.jsonl (con --source local)")
    return p.parse_args()


def stage_csv(args: argparse.Namespace) -> list[str]:
    """Deja el CSV de datos en resources/obd.csv. Devuelve las columnas PID."""
    if args.source == "csv":
        if not args.csv or not args.csv.is_file():
            sys.exit("--source csv requiere --csv <ruta> existente.")
        shutil.copy(args.csv, RES / "obd.csv")
        return csv_columns(args.csv)

    docs = from_jsonl(args.local)
    if not docs:
        sys.exit(f"Sin documentos en '{args.local}'. Captura datos con "
                 "captura_datos_mazda_bt50 primero (o usa --source csv).")
    stamp = f"obd_{datetime.now():%Y%m%d_%H%M%S}.csv"
    out_csv = DATA_DIR / stamp
    cols = write_wide_csv(docs, out_csv)
    if not cols:
        sys.exit("Los documentos no tienen PIDs numéricos.")
    shutil.copy(out_csv, RES / "obd.csv")
    print(f"Datos: {out_csv} ({len(docs)} lecturas)")
    return cols


def write_model_description(cols: list[str]) -> None:
    vars_xml, outs_xml = [], []
    for i, name in enumerate(cols):
        vars_xml.append(
            f'    <ScalarVariable name="{name}" valueReference="{i}" '
            'variability="continuous" causality="output" '
            'initial="calculated">\n'
            '      <Real />\n'
            '    </ScalarVariable>\n')
        outs_xml.append(
            f'      <Unknown index="{i + 1}" dependencies="" />\n')
    xml = (
        '<?xml version=\'1.0\' encoding=\'utf-8\'?>\n'
        '<fmiModelDescription fmiVersion="2.0" modelName="OBDReplay" '
        f'guid="{uuid.uuid4()}" author="obd2_simulacion" '
        f'generationDateAndTime="'
        f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}" '
        'variableNamingConvention="flat" generationTool="unifmu">\n'
        '  <CoSimulation modelIdentifier="unifmu" '
        'needsExecutionTool="true" '
        'canNotUseMemoryManagementFunctions="false" '
        'canHandleVariableCommunicationStepSize="true" />\n'
        '  <ModelVariables>\n' + "".join(vars_xml) +
        '  </ModelVariables>\n'
        '  <ModelStructure>\n'
        '    <Outputs>\n' + "".join(outs_xml) +
        '    </Outputs>\n'
        '    <InitialUnknowns>\n' + "".join(outs_xml) +
        '    </InitialUnknowns>\n'
        '  </ModelStructure>\n'
        '</fmiModelDescription>\n')
    (FMU_DIR / "modelDescription.xml").write_text(xml, encoding="utf-8")
    # Copia dentro de resources/: algunos runtimes (unifmu.dll) montan
    # solo binaries/ + resources/ y el backend no encuentra el XML en
    # el nivel superior. Con la copia local siempre está al lado.
    (RES / "modelDescription.xml").write_text(xml, encoding="utf-8")


def write_launch_toml() -> None:
    py = Path(sys.executable).as_posix()
    (RES / "launch.toml").write_text(
        'backend = "grpc"\n\n'
        '[grpc]\n'
        'linux = ["python3", "backend_grpc.py"]\n'
        'macos = ["python3", "backend_grpc.py"]\n'
        f'windows = ["{py}", "backend_grpc.py"]\n\n'
        '[zmq]\n'
        'linux = ["python3", "backend_schemaless_rpc.py"]\n'
        'macos = ["python3", "backend_schemaless_rpc.py"]\n'
        'serialization_format = "Pickle"\n'
        'windows = ["python", "backend_schemaless_rpc.py"]\n',
        encoding="utf-8")


def pack_fmu() -> None:
    with zipfile.ZipFile(OUT_FMU, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(FMU_DIR.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(FMU_DIR).as_posix())


def main() -> None:
    args = parse_args()
    cols = stage_csv(args)
    if not cols:
        sys.exit("El CSV no tiene columnas de PIDs.")
    write_model_description(cols)
    write_launch_toml()
    pack_fmu()
    print(f"OK: {OUT_FMU}")
    print(f"Salidas FMU ({len(cols)}): {', '.join(cols)}")


if __name__ == "__main__":
    main()
