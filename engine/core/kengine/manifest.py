"""TOOL_MANIFEST.json: estado real de cada herramienta. Solo `verify` y las pruebas lo promueven a 'verified'."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .env import ENGINE

MANIFEST = ENGINE / "manifest" / "TOOL_MANIFEST.json"
# Orden creciente de confianza. 'rejected/deferred/blocked' son estados terminales documentados.
STATUSES = ["rejected", "deferred", "blocked", "selected", "installed", "integrated", "tested", "verified"]


def load() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    MANIFEST.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def set_tool(tool_id: str, **fields) -> dict:
    data = load()
    tool = data["tools"].setdefault(tool_id, {})
    if "status" in fields and fields["status"] not in STATUSES:
        raise ValueError(f"estado inválido: {fields['status']} (válidos: {STATUSES})")
    tool.update({k: v for k, v in fields.items() if v is not None})
    for k in ("last_failure", "skipped"):          # None = borrar (antes un fallo viejo quedaba para siempre)
        if k in fields and fields[k] is None:
            tool.pop(k, None)
    tool["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save(data)
    return tool


def summary() -> dict:
    out: dict[str, list[str]] = {}
    for tid, t in load()["tools"].items():
        out.setdefault(t.get("status", "selected"), []).append(tid)
    return out
