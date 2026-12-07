#!/usr/bin/env python3
"""Prefijo ESTABLE de la línea de tiempo: las escenas (de la primera hacia adelante) cuyas líneas ya tienen duración REAL en durs_v6.json.
Sus planos no cambian aunque la narración siga generándose, así que se pueden renderizar ya.

  python estable.py            → imprime «a-b» (índices de plano del prefijo estable) y escenas estables
  python estable.py --lanzar   → regenera planos.json y lanza render_planos.py --solo 0-b si no hay otro render en marcha
"""
import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import tiempos_v4 as T  # noqa: E402


def prefijo():
    d, _ = T._durs()
    L = T.guion_lineas.lineas()
    por_esc = {}
    for x in L:
        por_esc.setdefault(x["esc"], []).append(x["id"])
    estables = []
    for e in T.escenas_texto():
        ids = por_esc.get(e["esc"], [])
        if all(i in d for i in ids):
            estables.append(e["esc"])
        else:
            break
    return estables


def main():
    est = prefijo()
    if "--lanzar" in sys.argv:
        subprocess.run([sys.executable, str(AQUI / "tomas.py")], check=True, stdout=subprocess.DEVNULL)
    P = json.loads((AQUI / "planos.json").read_text())
    n = 0
    for p in P:
        if p["esc"] in est:
            n += 1
        else:
            break
    print(f"escenas estables: {len(est)} ({est[-1] if est else '-'}) · planos 0-{n - 1}")
    if "--lanzar" in sys.argv and n:
        ya = subprocess.run(["pgrep", "-f", "render_planos.py"], capture_output=True).stdout.strip()
        if ya:
            print("ya hay un render en marcha")
            return
        subprocess.Popen(["nohup", str(AQUI.parent.parent / ".venv_render/bin/python"), str(AQUI / "render_planos.py"), "--workers", "2", "--nice", "19", "--solo", f"0-{n - 1}"],
                         stdout=open(AQUI.parent / "video/cache/v5/render_estable.log", "a"), stderr=subprocess.STDOUT, cwd=AQUI)
        print("render lanzado")


if __name__ == "__main__":
    main()
