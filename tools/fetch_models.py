#!/usr/bin/env python3
"""Descarga los modelos listados en tools/models.txt a models/hf (gitignored)."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / "models" / "hf"))
from huggingface_hub import snapshot_download, hf_hub_download

for linea in (ROOT / "tools" / "models.txt").read_text().splitlines():
    linea = linea.split("#")[0].strip()
    if not linea:
        continue
    partes = linea.split()
    try:
        if len(partes) == 1:
            p = snapshot_download(partes[0])
        else:
            p = hf_hub_download(partes[0], partes[1])
        print("OK ", linea, "->", p)
    except Exception as e:  # sigue con el resto
        print("ERR", linea, e, file=sys.stderr)
