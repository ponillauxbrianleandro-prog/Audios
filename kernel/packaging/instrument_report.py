#!/usr/bin/env python3
"""Lee la salida cruda de `adb shell am instrument -w -r …` (las pruebas instrumentadas de la app, corridas en el emulador) y la reduce a un resumen que CI puede exigir.

    python packaging/instrument_report.py instrument.txt [--expect-min 9] [--json-out resumen.json]

Sale con código 0 solo si corrieron al menos --expect-min pruebas (una suite que se achica sola no pasa), NINGUNA falló ni dio error, el proceso no se cayó y el corredor arrancó.
Las pruebas omitidas por una suposición (`assumeTrue`: «acá no hay otra interfaz de red que sondear») se cuentan y se nombran, pero no son fallo. Códigos de estado de Android:
1 = empezó · 0 = bien · -1 = error · -2 = falló · -3 = ignorada · -4 = suposición no cumplida."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

STATUS = re.compile(r"^INSTRUMENTATION_STATUS: ([A-Za-z_]+)=(.*)$")
CODE = re.compile(r"^INSTRUMENTATION_STATUS_CODE: (-?\d+)\s*$")


def parse(text: str) -> dict:
    results: dict[str, dict] = {}
    block: dict[str, str] = {}
    last_key = None
    runner_failed = crashed = False
    short_msg = ""
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.rstrip("\r")
        m = STATUS.match(line)
        if m:
            last_key = m.group(1)
            block[last_key] = m.group(2)
            continue
        m = CODE.match(line)
        if m:
            code, name = int(m.group(1)), block.get("test")
            if name:                                               # 1 = «empezó»: queda anotada; el estado final de la misma prueba la reemplaza (si no llega, la suite se cortó)
                results[name] = {"code": code, "class": block.get("class", ""), "error": (block.get("stack") or "").strip()[:1500]}
            block, last_key = {}, None
            continue
        if line.startswith("INSTRUMENTATION_FAILED"):
            runner_failed = True
        elif line.startswith("INSTRUMENTATION_RESULT: shortMsg="):
            short_msg = line.split("=", 1)[1]
            crashed = crashed or "crash" in short_msg.lower()
        elif line.startswith("INSTRUMENTATION_RESULT: longMsg="):
            crashed = crashed or "crash" in line.lower()
        elif last_key and not line.startswith("INSTRUMENTATION_"):   # continuación de un valor de varias líneas (la pila de una falla)
            block[last_key] = block.get(last_key, "") + "\n" + line
    ok = sorted(n for n, r in results.items() if r["code"] == 0)
    failed = {n: r["error"] or f"código {r['code']}" for n, r in sorted(results.items()) if r["code"] in (-1, -2)}
    omitted = sorted(n for n, r in results.items() if r["code"] in (-3, -4))
    return {"total": len(results), "ok": len(ok), "failed": failed, "omitted": omitted, "crashed": crashed, "runner_failed": runner_failed, "short_msg": short_msg, "passed_tests": ok}


def verdict(r: dict, expect_min: int) -> list[str]:
    """Los motivos por los que NO pasa (lista vacía = pasa)."""
    why = []
    if r["runner_failed"]:
        why.append("el corredor de pruebas no arrancó (INSTRUMENTATION_FAILED)")
    if r["crashed"]:
        why.append(f"el proceso de la app se cayó durante las pruebas ({r['short_msg'] or 'Process crashed'})")
    if r["failed"]:
        why.append(f"{len(r['failed'])} prueba(s) fallaron: {', '.join(r['failed'])}")
    if r["total"] < expect_min:
        why.append(f"corrieron {r['total']} pruebas y se esperaban al menos {expect_min}")
    if r["total"] and r["ok"] + len(r["omitted"]) != r["total"] and not r["failed"]:
        why.append("hay pruebas sin resultado final (la suite se cortó)")
    return why


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("raw", type=Path)
    ap.add_argument("--expect-min", type=int, default=1)
    ap.add_argument("--json-out", type=Path)
    a = ap.parse_args()
    text = a.raw.read_text(encoding="utf-8", errors="replace") if a.raw.is_file() else ""
    r = parse(text)
    why = verdict(r, a.expect_min)
    for n in r["passed_tests"]:
        print(f"OK   {n}")
    for n, e in r["failed"].items():
        print(f"MAL  {n}\n     {e.splitlines()[0] if e else ''}")
    for n in r["omitted"]:
        print(f"OMITIDA  {n}")
    print(f"\n{r['ok']}/{r['total']} pruebas instrumentadas bien" + (f" · {len(r['omitted'])} omitidas" if r["omitted"] else "") + ("" if not why else " · MAL: " + " | ".join(why)))
    if os.environ.get("GITHUB_ACTIONS"):                       # las anotaciones del trabajo se leen por la API aunque los artefactos no se puedan bajar
        def esc(s: str) -> str:
            return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        for n, e in list(r["failed"].items())[:9]:
            print(f"::error title=prueba {n}::{esc(e[:1500])}")
        print(f"::notice title=pruebas instrumentadas::{esc(str(r['ok']) + '/' + str(r['total']) + ' bien; fallaron: ' + (', '.join(r['failed']) or 'ninguna'))}")
    if a.json_out:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps({"ok": r["ok"], "total": r["total"], "failed": list(r["failed"]), "omitted": r["omitted"], "problems": why}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main())
