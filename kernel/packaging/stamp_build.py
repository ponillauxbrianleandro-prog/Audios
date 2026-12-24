#!/usr/bin/env python3
"""Sella la compilación: escribe kernel_ai/data/build.json (commit y fecha) antes de armar un paquete, para que la app instalada sepa qué versión es
y pueda avisar si en la página de descargas hay una más nueva. Uso: python packaging/stamp_build.py   (toma GITHUB_SHA o el commit de git)."""
from __future__ import annotations

import datetime
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    commit = os.environ.get("GITHUB_SHA") or subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    stamp = {"commit": commit, "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    out = ROOT / "kernel_ai" / "data" / "build.json"
    out.write_text(json.dumps(stamp) + "\n", encoding="utf-8")
    print(f"sello de compilación: {stamp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
