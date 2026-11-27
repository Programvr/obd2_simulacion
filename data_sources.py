"""Fuentes de datos para el gemelo digital.

Dos origenes (ambos datos capturados por captura_datos_obd2) -> mismo
formato de CSV ancha que consume el FMU:

    local : data/readings_local.jsonl del capturador (espejo offline)
    csv   : un CSV ancho ya generado (export del dashboard o el
            generador sintetico src/generate_synthetic.py del capturador)
"""

import csv
import json
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Origenes
# ------------------------------------------------------------------
def from_jsonl(path: Path) -> list[dict]:
    """Lecturas del espejo local del capturador (readings_local.jsonl)."""
    docs = []
    if not path.exists():
        return docs
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
                ts = d.get("timestamp")
                if isinstance(ts, str):
                    d["timestamp"] = datetime.fromisoformat(ts)
                docs.append(d)
            except (ValueError, KeyError) as exc:
                logger.warning("Linea corrupta en %s: %s", path, exc)
    return docs


# ------------------------------------------------------------------
# Conversion a CSV ancha (timestamp + una columna por PID)
# ------------------------------------------------------------------
def _ts(d: dict) -> datetime:
    ts = d.get("timestamp")
    if isinstance(ts, datetime):
        return ts
    try:
        return datetime.fromisoformat(str(ts))
    except ValueError:
        return datetime.min


def write_wide_csv(docs: list[dict], out_path: Path) -> list[str]:
    """Escribe docs Mongo/JSONL como CSV ancha. Devuelve los PIDs."""
    keys = sorted({k for d in docs
                   for k, v in (d.get("readings") or {}).items()
                   if isinstance(v, (int, float))})
    if not keys:
        return []
    docs = sorted(docs, key=_ts)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp", *keys])
        for d in docs:
            ts = _ts(d)
            if ts == datetime.min:
                continue
            r = d.get("readings") or {}
            w.writerow([ts.replace(tzinfo=None).isoformat(sep=" "),
                        *[r.get(k, "") for k in keys]])
    return keys


def csv_columns(path: Path) -> list[str]:
    """Columnas PID de un CSV ancha ya existente."""
    with open(path, newline="", encoding="utf-8") as fh:
        return [c for c in next(csv.reader(fh)) if c and c != "timestamp"]
