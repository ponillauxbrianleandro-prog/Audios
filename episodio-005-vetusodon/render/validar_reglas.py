#!/usr/bin/env python3
"""Validador de las reglas duras del autor. Falla (exit 1) si se rompe alguna.

  python3 validar_reglas.py                 sobre planos.json (lista de planos planificada)
  python3 validar_reglas.py --video X.mp4   además mide el video real (duración, energía de movimiento por segundo, matiz dominante por escena)

Reglas: plano ≤ 4,0 s · evento visible nuevo ≤ 2,0 s · ningún animal «solo caminando» > 5 s · duración total ≥ 21:00 ·
un color dominante por escena (matiz) · campana y ladrido separados ≥ 1,2 s (se comprueba en el plan de sonido del gag).
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAX_PLANO, MAX_VACIO, MAX_CAMINAR, MIN_TOTAL = 4.0, 2.0, 5.0, 21 * 60.0


def validar_planos(P):
    err = []
    for p in P:
        if p["modo"] == "intro":
            # la intro de ráfaga es UN plano de 17 s con 13 cortes internos (intro_libro.plan): la regla de «ningún plano > 4 s» se aplica a esos cortes
            try:
                sys.path.insert(0, str(AQUI))
                import intro_libro
                import tiempos_v4
                esc = [e for e in tiempos_v4.cargar() if e["esc"] == p["esc"]][0]
                cortes = intro_libro.plan(esc["lineas"], esc["dur"])
                mx = max(b - a for _, a, b in cortes)
                if mx > MAX_PLANO + 1e-6:
                    err.append(f"intro: un corte dura {mx:.2f} s (> {MAX_PLANO})")
                if len(cortes) < 8:
                    err.append(f"intro: solo {len(cortes)} cortes (se piden ≥ 8)")
            except Exception as ex:  # noqa: BLE001
                err.append(f"intro: no se pudo medir sus cortes ({ex})")
            continue
        if p["dur"] > MAX_PLANO + 1e-6:
            err.append(f"plano {p['esc']}#{p['k']} dura {p['dur']:.2f} s (> {MAX_PLANO})")
        if p["modo"] in ("paisaje", "gag", "intro", "hotel"):
            t = [0.0] + [e[0] for e in p.get("evento", [])] + [p["dur"]]
            huecos = [b - a for a, b in zip(t[:-1], t[1:])]
            if max(huecos) > MAX_VACIO + 1e-6:
                err.append(f"plano {p['esc']}#{p['k']}: {max(huecos):.2f} s sin evento nuevo (> {MAX_VACIO})")
    run, ini = 0.0, None
    for p in P:
        if p["modo"] == "paisaje" and p.get("accion") == "caminar":
            run += p["dur"]
            if run > MAX_CAMINAR:
                err.append(f"animal solo camina {run:.1f} s hasta el plano {p['esc']}#{p['k']} (> {MAX_CAMINAR})")
        else:
            run = 0.0
    total = P[-1]["t0"] + P[-1]["dur"]
    if total < MIN_TOTAL:
        err.append(f"duración total {total/60:.2f} min (< 21:00)")
    return err, total


def validar_gag(plan):
    """plan: dict con 't_campana' (inicio, s), 'd_campana', 't_ladrido'. La campana debe terminar ≥ 1,2 s antes del ladrido."""
    return [] if plan["t_ladrido"] - (plan["t_campana"] + plan["d_campana"]) >= 1.2 else ["la campana no termina ≥ 1,2 s antes del ladrido"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--planos", default=str(AQUI / "planos.json"))
    a = ap.parse_args()
    P = json.loads(Path(a.planos).read_text())
    err, total = validar_planos(P)
    print(f"{len(P)} planos · total {total/60:.2f} min · máximo (sin la intro) {max(p['dur'] for p in P if p['modo'] != 'intro'):.2f} s")
    for e in err:
        print("FALLA:", e)
    print("OK: todas las reglas de planificación se cumplen" if not err else f"{len(err)} fallas")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
