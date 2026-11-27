# obd2_simulacion — Gemelo digital (lado simulación)

Tercer proyecto del stack OBD-II: convierte las lecturas capturadas en
un **`OBDReplay.fmu`** (FMI 2.0, Co-Simulation) que reproduce las señales
reales (rpm, velocidad, MAP, temperaturas…) como salidas en el tiempo —
listo para importar en MATLAB/Simulink.

```text
captura_datos_obd2 ──► MongoDB Atlas ──► obd2_dashboard (gráficas)
        │                                    └── botón ⬇ → CSV
        ├── data/readings_local.jsonl   (espejo de cada captura)
        └── data/obd_synthetic.csv      (python -m src.generate_synthetic)
                           │
                    obd2_simulacion ──► OBDReplay.fmu ──► Simulink
```

Este proyecto **solo empaqueta el FMU**: no se conecta a MongoDB ni
genera datos. Toda la data (real o sintética) proviene de archivos
que deja `captura_datos_obd2`.

## Paso a paso

### 1. Entorno (una sola vez)

```powershell
cd C:\Repositorio_code\obd2_simulacion
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

(o reutiliza el venv del capturador — ya tiene grpcio/protobuf/fmpy).

### 2. Generar el FMU

```powershell
# Desde el espejo local del capturador (readings_local.jsonl — fuente
# por defecto, se escribe SIEMPRE con o sin internet):
.\.venv\Scripts\python.exe build_fmu.py

# Desde un CSV ancho (export del dashboard o dataset sintético):
.\.venv\Scripts\python.exe build_fmu.py --source csv --csv ..\captura_datos_obd2\data\obd_synthetic.csv
```

Sin datos reales a mano puedes generar un set sintético del Corsa 1400:

```powershell
cd ..\captura_datos_obd2
.\.venv\Scripts\python.exe -m src.generate_synthetic   # data/obd_synthetic.csv
```

Produce `OBDReplay.fmu` + deja el CSV ancho usado en `data/`.

### 3. Probar el FMU sin MATLAB (recomendado)

```powershell
.\.venv\Scripts\python.exe -c "import fmpy; fmpy.dump('OBDReplay.fmu')"
.\.venv\Scripts\python.exe test_fmu.py   # simula 10 s y muestra rpm/coolant/voltaje
```

> El FMU lanza el backend grpc con el Python registrado en `launch.toml`
> (el `sys.executable` con que corriste `build_fmu.py`); esa instalación
> necesita `grpcio` y `protobuf`. La primera simulación tarda unos
> segundos mientras arranca el backend.

### 4. Importar en Simulink

1. Library Browser → **Simulink > User-Defined Functions > FMU**.
2. Doble clic al bloque → "FMU name" → `OBDReplay.fmu`.
3. Las salidas del bloque son los PIDs → conecta scopes/To Workspace.

> **Requisito en runtime**: el FMU lanza el Python registrado en
> `fmu_work/obd_replay/resources/launch.toml` (el `sys.executable` con
> que corriste `build_fmu.py`) — esa instalación necesita `grpcio` +
> `protobuf`. Es decir: simula en la misma máquina/venv, o instala
> esas dependencias allí.

## Ruta alternativa: exportar el FMU desde Simulink

`matlab/build_obd_model.m` genera `obd_replay.slx` (reloj + 1 LUT por
PID) leyendo el CSV más reciente de `data/`. Luego `export_obd_fmu.m`
(o Simulation → Save As → Export Model To → Standalone FMU) produce un
FMU **autocontenido** (sin Python en runtime) — requiere FMU Builder
o Simulink Compiler/Coder.

```matlab
cd('C:\Repositorio_code\obd2_simulacion\matlab')
build_obd_model   % crea obd_replay.slx
export_obd_fmu    % -> .fmu autocontenido
```

## Estructura

```text
obd2_simulacion/
├── build_fmu.py            # CLI: fuente de datos → OBDReplay.fmu
├── data_sources.py         # jsonl / csv → CSV ancha
├── data/                   # CSVs generados por build (gitignored)
├── fmu_work/obd_replay/    # scaffold UniFMU (binarios + backend)
│   ├── modelDescription.xml   # se regenera en cada build
│   └── resources/
│       ├── model.py        # slave: reproduce el CSV (hold último valor)
│       ├── obd.csv         # datos (se regenera en cada build)
│       └── launch.toml     # backend zmq → python de este venv
└── matlab/                 # ruta B: modelo Simulink → FMU nativo
```
