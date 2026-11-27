"""Valida OBDReplay.fmu contra la captura original (readings_local.jsonl).

    python validate_fmu.py

Metodologia
-----------
Ground truth : las 244 lecturas del log (JSONL). El FMU hace replay
               zero-order-hold (ZOH), asi que compararlo punto a punto
               con las marcas del log daria error ~0 (es el mismo dato).
               La evaluacion honesta es de *fidelidad de reconstruccion*:
               se interpola linealmente el log (referencia continua) y se
               compara contra la salida ZOH del FMU en una grilla fina.

MAPE         : mean(|fmu - ref| / |ref|) solo donde |ref| > eps.
wMAPE        : sum|fmu - ref| / sum|ref| (robusto con valores ~0).
Pearson R    : correlacion entre la serie FMU y la referencia.
Latencia FMU : wall-time por do_step, medido (a) end-to-end con fmpy y
               (b) directo sobre model.py del backend (sin overhead FMI).
"""

import json
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np

import fmpy

HERE = Path(__file__).resolve().parent
FMU = HERE / "OBDReplay.fmu"
JSONL = Path(r"C:\Repositorio_code\captura_datos_mazda_bt50\data\readings_local.jsonl")

PIDS = ["rpm", "intake_pressure", "fuel_rail_pressure_direct",
        "maf", "coolant_temp", "engine_load", "intake_temp",
        "accelerator_pos_d"]

GRID_STEP = 0.5          # s — grilla de comparacion (fina vs ciclo ~1.6 s)
EPS_FRAC = 0.01          # umbral relativo al maximo para el MAPE


def load_ground_truth(path: Path):
    t, vals = [], {p: [] for p in PIDS}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            t.append(datetime.fromisoformat(d["timestamp"]).timestamp())
            r = d["readings"]
            for p in PIDS:
                vals[p].append(float(r.get(p, np.nan)))
    t = np.asarray(t)
    t = t - t[0]
    return t, {p: np.asarray(v) for p, vals_ in vals.items()
               for v in [vals_]}


def bench_backend_do_step(t_end: float, n_steps: int = 5000):
    """Latencia del do_step del backend Python (sin gRPC/FMI wrapper)."""
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(FMU) as z:
            for n in z.namelist():
                if n.startswith("resources/") and "__pycache__" not in n:
                    z.extract(n, td)
        sys.path.insert(0, str(Path(td) / "resources"))
        try:
            from model import Model
            m = Model()
            ts = np.linspace(0.0, t_end, n_steps)
            dt = t_end / n_steps
            t0 = time.perf_counter()
            for tt in ts:
                m.do_step(tt, dt, True)
            wall = time.perf_counter() - t0
        finally:
            sys.path.pop(0)
    return wall / n_steps * 1000  # ms por paso


def main() -> None:
    t_log, gt = load_ground_truth(JSONL)
    t_end = float(t_log[-1])
    print(f"Log: {len(t_log)} lecturas | ventana 0-{t_end:.1f} s")

    # --- 1) Simulacion FMU (end-to-end, incluye wrapper FMI/gRPC) ---
    t0 = time.perf_counter()
    res = fmpy.simulate_fmu(str(FMU), stop_time=t_end,
                            step_size=GRID_STEP, output=PIDS)
    wall = time.perf_counter() - t0
    t_sim = res["time"]
    n_steps = int(round(t_end / GRID_STEP))
    print(f"fmpy: {len(t_sim)} puntos | wall={wall:.2f} s | "
          f"~{wall / n_steps * 1000:.2f} ms/paso end-to-end")

    # --- 2) Metricas por PID: FMU vs referencia interpolada ---
    print(f"\n{'PID':<28} {'MAPE%':>8} {'wMAPE%':>8} {'Pearson R':>10}")
    out = {}
    for p in PIDS:
        # referencia = interpolacion del log; solo muestras donde el PID existe
        v = gt[p]
        ok = ~np.isnan(v)
        if ok.sum() < 2:
            print(f"{p:<28} {'—':>8} {'—':>8} {'—':>10}  (sin datos)")
            continue
        ref = np.interp(t_sim, t_log[ok], v[ok])
        fmu = res[p]
        err = np.abs(fmu - ref)
        eps = max(np.nanmax(np.abs(ref)) * EPS_FRAC, 1e-9)
        mask = np.abs(ref) > eps
        mape = float(np.mean(err[mask] / np.abs(ref[mask])) * 100)
        wmape = float(np.nansum(err) / np.nansum(np.abs(ref)) * 100)
        r = float(np.corrcoef(fmu, ref)[0, 1])
        out[p] = (mape, wmape, r)
        print(f"{p:<28} {mape:>8.2f} {wmape:>8.2f} {r:>10.4f}")

    # --- 3) Latencia do_step del backend ---
    ms = bench_backend_do_step(t_end)
    print(f"\nBackend do_step (sin wrapper): {ms:.4f} ms/paso "
          f"(media de 5000 pasos)")


if __name__ == "__main__":
    main()
