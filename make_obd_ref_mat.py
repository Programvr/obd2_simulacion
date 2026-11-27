r"""Genera obd_ref.mat (entrada del From Workspace) SIN MATLAB.

    python make_obd_ref_mat.py [--out C:\...\obd_ref.mat] [--csv obd_x.csv]

Equivale a matlab/prepare_validation_data.m: lee el CSV ancho, convierte
el timestamp a segundos relativos, interpola los huecos de captura
(lineal, bordes constantes = mismo resultado que fillmissing+nearest)
y guarda obd_ref (Nx9), stop_time y pid_names en formato MAT v5.

Por defecto usa el obd_2*.csv mas reciente de data/ y deja el .mat en
Downloads para subirlo a MATLAB Drive.
"""

import argparse
import csv
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.io import savemat

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = Path.home() / "Downloads" / "obd_ref.mat"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    csv_path = args.csv
    if csv_path is None:
        cands = sorted((HERE / "data").glob("obd_2*.csv"),
                       key=lambda p: p.stat().st_mtime)
        if not cands:
            raise SystemExit("Sin obd_2*.csv en data/.")
        csv_path = cands[-1]
    print(f"CSV origen: {csv_path}")

    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cols = [c for c in rows[0] if c != "timestamp"]

    t0 = datetime.fromisoformat(rows[0]["timestamp"]).timestamp()
    t = np.array([datetime.fromisoformat(r["timestamp"]).timestamp() - t0
                  for r in rows])

    X = np.empty((len(rows), len(cols)))
    for j, c in enumerate(cols):
        v = np.array([float(r[c]) if (r.get(c) or "").strip() else np.nan
                      for r in rows])
        ok = ~np.isnan(v)
        # fillmissing('linear', EndValues='nearest') == interp en indices
        X[:, j] = np.interp(np.arange(len(v)),
                            np.where(ok)[0], v[ok])

    obd_ref = np.column_stack([t, X])
    stop_time = float(t[-1])
    pid_names = np.array(cols, dtype=object).reshape(1, -1)  # cellstr

    savemat(args.out, {"obd_ref": obd_ref,
                       "stop_time": stop_time,
                       "pid_names": pid_names})
    print(f"OK: {args.out}")
    print(f"Muestras: {len(t)} | Stop Time = {stop_time:.4f} s")
    print("Columnas: " + ", ".join(cols))


if __name__ == "__main__":
    main()
