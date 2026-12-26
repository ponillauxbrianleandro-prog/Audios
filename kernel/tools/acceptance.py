"""Arnés de aceptación de «Obra nueva»: por cada imagen, dos corridas y la evidencia de cada una.

    python kernel/tools/acceptance.py IMAGEN [IMAGEN ...] --out CARPETA [--quality rapida|normal|exhaustiva] [--runs A,B] [--text-b "otro personaje"]

· A = sin pedir nada (Kernel decide todo: mismo personaje, otra pose, animaciones, variantes).
· B = «otro personaje» (o el texto que pases en --text-b): diseño nuevo en el mismo estilo, para demostrar que no es un recorte.

Cada corrida va a una biblioteca TEMPORAL (no toca ~/.kernel) y deja en CARPETA/<imagen>_<A|B>/ la obra, las animaciones, las variantes, la ficha de diseño y
`evidence.json` con lo medido: tiempos por etapa, pinceladas, auditorías de cada animación (largo de huesos, deslizamiento del pie, piezas sueltas), qué se descartó
por no ser del personaje, qué capacidades usó, y la revisión del código del generador (no importa nada que lea imágenes). Las métricas malas se listan igual que las buenas
(sección «Lo que salió mal»). Al final escribe `RESUMEN.md`.

Las imágenes de entrada NO se copian a la carpeta de evidencia (solo su huella SHA-256): son de quien las trae. La línea base de Kernel 0.2 está en docs/AUDITORIA_0.3.md."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

KEEP = ("obra.png", "obra_vs_original.png", "variants.png", "new.png", "new_vs_original.png", "edit.png", "edit_compare.png", "card.json", "card_new.json", "report.json", "see.jpg")
KEEP_PREFIX = ("anim_",)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_one(image: Path, tag: str, text: str, quality: str, out_root: Path) -> dict:
    """Una corrida de «Obra nueva» en una biblioteca temporal. -> dict de evidencia."""
    home = tempfile.mkdtemp(prefix="kernel_accept_")
    os.environ["KERNEL_HOME"] = home
    try:
        from kernel_ai.character import atelier
        from kernel_ai.character.library import Library
        from kernel_ai.character.mannequin import guard

        lib = Library()
        name = image.stem[:40]
        cid = lib.create(name)["id"]
        lib.add_image(cid, str(image))
        t0 = time.time()
        err = None
        run = None
        try:
            run = atelier.make(lib, cid, {"quality": quality, "text": text})
        except Exception as e:                                            # una corrida que falla se REPORTA, no se esconde
            err = f"{type(e).__name__}: {e}"
        seconds = round(time.time() - t0, 1)
        dest = out_root / f"{image.stem}_{tag}"
        shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True)
        ev: dict = {"image": image.name, "image_sha256": _sha(image), "run": tag, "request": text or "(ninguno)", "quality": quality, "seconds": seconds, "error": err}
        if run is None:
            (dest / "evidence.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
            return ev
        folder = lib.run_dir(cid, run["id"])
        for f in folder.iterdir():
            if f.is_file() and (f.name in KEEP or f.name.startswith(KEEP_PREFIX)):
                shutil.copy2(f, dest / f.name)
        rep = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        sec = {s["key"]: s for s in run["sections"]}
        see = sec.get("see", {})
        obra = sec.get("obra", {})
        report = rep.get("report", {})
        audits = {s["action"]: s["audit"] for s in run["sections"] if s.get("action") and s.get("audit")}
        ev.update({
            "mode": run["mode"], "style": run["style"]["title"], "timings_s": run["timings"], "warnings": run["warnings"],
            "strokes": obra.get("total_strokes"), "strokes_replay_exact": (obra.get("metrics") or {}).get("strokes_exact_sum"),
            "pose": obra.get("pose"), "view_deg": obra.get("yaw"),
            "excluded_from_character": [{"name": e["name"], "reason": e["reason"]} for e in see.get("excluded", [])],
            "card_bytes": report.get("generator_inputs", {}).get("card_bytes"), "card_digest": report.get("generator_inputs", {}).get("card_digest"),
            "pose_vs_original_deg": report.get("pose_deg"), "cannot_represent": report.get("cannot_represent"),
            "audits": audits, "capabilities": report.get("capabilities"),
            "variants": [v["name"] for v in sec.get("variants", {}).get("variants", [])],
            "new_character": ({"name": sec["new"]["title"], "novel": sec["new"].get("novel"), "novelty": sec["new"].get("novelty")} if "new" in sec else None),
            "generator_guard": guard.scan_generator(),
            "report_lines": rep.get("lines", []),
        })
        (dest / "evidence.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return ev
    finally:
        shutil.rmtree(home, ignore_errors=True)


def bad_things(ev: dict) -> list:
    """Todo lo que salió mal o a medias, para que no se pierda entre lo bueno."""
    bad = []
    if ev.get("error"):
        bad.append(f"la corrida falló: {ev['error']}")
        return bad
    g = ev.get("generator_guard") or {}
    if g.get("violations"):
        bad.append(f"el generador viola el aislamiento: {g['violations']}")
    for w in ev.get("warnings") or []:
        bad.append(f"aviso: {w}")
    if ev.get("strokes_replay_exact") is False:
        bad.append("las pinceladas guardadas no reproducen exactamente la obra final")
    for act, a in (ev.get("audits") or {}).items():
        if a.get("bone_dev_pct", 0) > 3.0:
            bad.append(f"animación «{act}»: el largo de los huesos varía {a['bone_dev_pct']} % (límite 3 %)")
        if a.get("foot_slide_pct", 0) > 1.5:
            bad.append(f"animación «{act}»: el pie de apoyo se desliza {a['foot_slide_pct']} % de la altura (límite 1,5 %)")
        if a.get("components", 1) > 1:
            bad.append(f"animación «{act}»: el dibujo tiene {a['components']} piezas sueltas")
    d = ev.get("pose_vs_original_deg")
    if isinstance(d, (int, float)) and d < 25:
        bad.append(f"la pose nueva se parece mucho a la original ({d}°)")
    nc = ev.get("new_character")
    if nc and nc.get("novel") is False:
        bad.append("el personaje nuevo no pasó todas las guardas de novedad")
    if ev.get("cannot_represent"):
        bad.append("no se pudo representar: " + "; ".join(ev["cannot_represent"]))
    return bad


def write_summary(results: list, out_root: Path) -> None:
    L = ["# Aceptación de «Obra nueva»", "", f"Calidad `{results[0]['quality']}` · {len(results)} corridas · generado por `kernel/tools/acceptance.py`.", "",
         "| Imagen (huella) | Corrida | Resultado | Tiempo | Pinceladas | Pose | Huesos / pie / piezas (peor animación) |", "|---|---|---|---|---|---|---|"]
    for ev in results:
        if ev.get("error"):
            L.append(f"| {ev['image']} (`{ev['image_sha256'][:10]}`) | {ev['run']} | **FALLÓ** | {ev['seconds']} s | – | – | – |")
            continue
        au = ev.get("audits") or {}
        worst = (f"{max((a.get('bone_dev_pct', 0) for a in au.values()), default=0)} % / {max((a.get('foot_slide_pct', 0) for a in au.values()), default=0)} % / "
                 f"{max((a.get('components', 1) for a in au.values()), default=1)}") if au else "–"
        L.append(f"| {ev['image']} (`{ev['image_sha256'][:10]}`) | {ev['run']} ({ev['mode']}) | {ev['style']} | {ev['seconds']} s | {ev.get('strokes')} | "
                 f"{ev.get('pose')} a {ev.get('view_deg')}° | {worst} |")
    L += ["", "## Lo que salió mal o a medias", ""]
    for ev in results:
        bt = bad_things(ev)
        L.append(f"### {ev['image']} · corrida {ev['run']}")
        L += [f"- {b}" for b in bt] or ["- (nada marcado por las revisiones automáticas; mirar igual las imágenes)"]
        L.append("")
    L += ["## Cómo leerlo", "",
          "- La obra sale de la **ficha de diseño** (colores, prendas, proporciones; unos pocos KB) y de una pose; el generador nunca recibe la imagen. La revisión del código del generador y los controles negativos están en `tests/test_mannequin.py`.",
          "- «Pose»: nombre y ángulo de cámara. «Huesos»: cuánto varía el largo de un hueso entre cuadros (0 % = rígido). «Pie»: deslizamiento del pie de apoyo como % de la altura. «Piezas»: piezas conectadas del dibujo (1 = sin partes sueltas).",
          "- Línea base de Kernel 0.2 con las mismas imágenes (97,6 % y 95,4 % de parecido, escenario, etc.): `kernel/docs/AUDITORIA_0.3.md`.", ""]
    (out_root / "RESUMEN.md").write_text("\n".join(L), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("images", nargs="+", help="imágenes de personajes (png, jpg, webp, gif)")
    ap.add_argument("--out", required=True, help="carpeta de salida (se crea)")
    ap.add_argument("--quality", default="normal", choices=["rapida", "normal", "exhaustiva"])
    ap.add_argument("--runs", default="A,B", help="A (sin pedido), B (otro personaje); por defecto las dos")
    ap.add_argument("--text-b", default="otro personaje", help="pedido de la corrida B")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for img in a.images:
        p = Path(img)
        if not p.is_file():
            print(f"no existe {p}", file=sys.stderr)
            return 2
        for tag in [r.strip().upper() for r in a.runs.split(",") if r.strip()]:
            text = a.text_b if tag == "B" else ""
            print(f"== {p.name} · corrida {tag}…", flush=True)
            ev = run_one(p, tag, text, a.quality, out)
            results.append(ev)
            print(f"   {ev.get('seconds')} s · " + ("FALLÓ: " + ev["error"] if ev.get("error") else f"{ev.get('strokes')} pinceladas · pose {ev.get('pose')}"), flush=True)
    write_summary(results, out)
    print(f"listo: {out / 'RESUMEN.md'}")
    return 1 if any(e.get("error") for e in results) else 0


if __name__ == "__main__":
    sys.exit(main())
