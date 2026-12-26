"""Comprobaciones del motor de rendimiento y de la inspección de capturas."""
from __future__ import annotations

import json
from pathlib import Path

from . import perf
from .checks_3d import _build
from .registry import VIEWER, check, ev


@check("performance-engine", "mide cuadros reales por perfil (LOW..CINEMATIC), responde a la carga, presupuestos con control negativo y genera PERFORMANCE_REPORT.md", quick=False)
def _performance_engine():
    d, _ = _build()
    glb = d / "hero.glb"
    base = [f"--model={glb}", "--anim=walk", "--t=0.2"]
    frames = 60
    rows = perf.compare_profiles(VIEWER, frames=frames, size="1280x720", user_args=base + ["--clones=9"])
    bad = [q for q, r in rows.items() if not r.get("ok")]
    if bad:
        return False, f"sin informe en los perfiles {bad}: {rows[bad[0]].get('log', '')[-300:]}", []
    sane = all(r["frames"] == frames and r["frame_ms"]["avg"] > 0 and r["draw_calls"] > 0 and r["primitives"] > 0 and r["rss_peak_mb"] > 50
               and r["renderer"] == "gl_compatibility" and "llvmpipe" in r["device"] for r in rows.values())
    ratio = rows["CINEMATIC"]["frame_ms"]["avg"] / rows["LOW"]["frame_ms"]["avg"]
    light = perf.profile(VIEWER, quality="HIGH", frames=frames, user_args=base + ["--clones=1"])
    light2 = perf.profile(VIEWER, quality="HIGH", frames=frames, user_args=base + ["--clones=1"])
    heavy = perf.profile(VIEWER, quality="HIGH", frames=frames, user_args=base + ["--clones=36"])
    load_prim = heavy["primitives"] / max(1, light["primitives"])
    load_draw = heavy["draw_calls"] / max(1, light["draw_calls"])
    load_time = heavy["frame_ms"]["avg"] / light["frame_ms"]["avg"]
    counts_stable = light["draw_calls"] == light2["draw_calls"] and light["primitives"] == light2["primitives"]
    time_stable = 0.5 < light["frame_ms"]["avg"] / light2["frame_ms"]["avg"] < 2.0
    b_light, b_heavy = perf.budget_check(light, "mobile"), perf.budget_check(heavy, "mobile")
    b_desktop = perf.budget_check(heavy, "desktop")
    budgets_ok = b_light["ok"] and (not b_heavy["ok"]) and b_desktop["ok"]
    # un perfil inválido debe rechazarse
    try:
        perf.profile(VIEWER, quality="ULTRA")
        rejected = False
    except ValueError:
        rejected = True
    md = perf.markdown_report(rows, "Informe de rendimiento — 10 copias del personaje demo, 1280×720")
    sweep = ["", "## Respuesta a la carga (perfil HIGH)", "", "| Copias | ms/cuadro | draw calls | primitivas |", "|---|---|---|---|",
             f"| 1 | {light['frame_ms']['avg']:.1f} | {light['draw_calls']:.0f} | {light['primitives']:.0f} |",
             f"| 36 | {heavy['frame_ms']['avg']:.1f} | {heavy['draw_calls']:.0f} | {heavy['primitives']:.0f} |", "",
             "Presupuestos de diseño orientativos (no medidos en hardware real): " + json.dumps(perf.BUDGETS), "",
             f"Comprobación móvil: 1 copia → {'cumple' if b_light['ok'] else 'NO cumple'}; 36 copias → {'cumple' if b_heavy['ok'] else 'NO cumple'}.", ""]
    from .env import ENGINE
    (ENGINE / "docs" / "PERFORMANCE_REPORT.md").write_text(md + "\n".join(sweep) + "\n")
    e = ev("performance-engine")
    (e / "profiles.json").write_text(json.dumps({"profiles": rows, "light": light, "heavy": heavy}, indent=1) + "\n")
    ok = sane and ratio >= 1.5 and load_prim >= 20 and load_draw >= 10 and load_time >= 1.5 and counts_stable and time_stable and budgets_ok and rejected
    note = (f"perfiles ms/cuadro={ {q: round(r['frame_ms']['avg'], 1) for q, r in rows.items()} }; CINEMATIC/LOW={ratio:.1f}x (>=1.5); carga 1->36 copias: primitivas x{load_prim:.0f} (>=20), "
            f"draw calls x{load_draw:.0f} (>=10), tiempo x{load_time:.1f} (>=1.5); conteos estables={counts_stable}, tiempos estables={time_stable}; presupuestos (1 copia móvil OK, 36 copias móvil falla, escritorio OK)={budgets_ok}; "
            f"perfil inválido rechazado={rejected}; línea base por software (llvmpipe)")
    return ok, note, [e / "profiles.json"]
