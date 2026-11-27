"""Simula OBDReplay.fmu LOCALMENTE y exporta las salidas a sim_out.csv.

    python export_fmu_output.py

Uso: plan B para Simulink Online. Si el bloque FMU no puede instanciarse
en la nube (backend Python externo no arranca), se simula el FMU aqui
con fmpy y el CSV resultante se sube a MATLAB Drive. En el modelo, el
bloque FMU se reemplaza por un segundo From Workspace alimentado con
sim_out — la comparacion/metricas quedan identicas.

Columnas del CSV: time + las mismas 8 salidas del FMU (orden alfabetico).
"""

import csv
from pathlib import Path

import fmpy
import numpy as np

HERE = Path(__file__).resolve().parent
FMU = HERE / "OBDReplay.fmu"
OUT = HERE / "sim_out.csv"

PIDS = ["accelerator_pos_d", "coolant_temp", "engine_load",
        "fuel_rail_pressure_direct", "intake_pressure", "intake_temp",
        "maf", "rpm"]

STOP_TIME = 389.4   # fin del log (244 lecturas, ~1.6 s/ciclo)
STEP_SIZE = 0.5     # paso de comunicacion (igual que en Simulink)


def main() -> None:
    res = fmpy.simulate_fmu(str(FMU), stop_time=STOP_TIME,
                            step_size=STEP_SIZE, output=PIDS)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["time", *PIDS])
        for i in range(len(res)):
            w.writerow([res["time"][i], *[res[p][i] for p in PIDS]])
    print(f"OK: {OUT} ({len(res)} filas, {STEP_SIZE} s/paso)")
    print("Subir a MATLAB Drive y en el modelo usar From Workspace.")


if __name__ == "__main__":
    main()
