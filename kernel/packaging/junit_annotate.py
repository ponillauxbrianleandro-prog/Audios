#!/usr/bin/env python3
"""Muestra en la corrida de GitHub las pruebas que fallaron, como anotaciones (así se leen sin bajar el registro). Uso: python packaging/junit_annotate.py pruebas.xml"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET


def esc(text: str, prop: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def annotations(path: str, limit: int = 10) -> list[str]:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return []
    out = []
    for case in root.iter("testcase"):
        for kind in ("failure", "error"):
            node = case.find(kind)
            if node is None:
                continue
            name = f"{case.get('classname', '')}::{case.get('name', '')}"
            detail = f"{node.get('message', '')}\n{(node.text or '')[-1500:]}"
            for stream in ("system-out", "system-err"):          # lo que se escribió y lo que se anotó en el log (con -o junit_logging=all)
                extra = (case.findtext(stream) or "").strip()
                if extra:
                    detail += f"\n--- {stream} ---\n{extra[-900:]}"
            out.append(f"::error title={esc(name, True)}::{esc(detail.strip())}")
    return out[:limit]


if __name__ == "__main__":
    for stream in (sys.stdout,):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    for line in annotations(sys.argv[1] if len(sys.argv) > 1 else "pruebas.xml"):
        print(line)
