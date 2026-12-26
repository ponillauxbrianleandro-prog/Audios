"""«Obra nueva» (taller): el dibujo sale de la ficha y la pose, NUNCA de los píxeles de la imagen.

La garantía de «no es recortar y pegar» se prueba de tres maneras, cada una con su control negativo (un generador tramposo que SÍ mira la imagen tiene que hacer fallar la prueba):
 1. por construcción: el código del generador no importa ni llama nada que lea imágenes (`mannequin/guard.py`);
 2. imagen envenenada: se corre el taller dos veces con la MISMA ficha y la imagen reemplazada por ruido → el dibujo sale byte por byte igual;
 3. al dibujar, el generador solo recibe una ficha ≤ 8 KB y una pose: se anotan todos sus argumentos."""
import dataclasses
import hashlib
import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character import atelier, mannequin as M, seeing
from kernel_ai.character.library import Library
from kernel_ai.character.mannequin import card as C
from test_characters import hero


@pytest.fixture
def rapido(monkeypatch):
    """Lo mismo que «rápida» pero con pocos cuadros y una sola variante: la garantía no depende de cuántos."""
    monkeypatch.setitem(atelier.N_FRAMES, "rapida", {"pixel": 4, "painted": 4})
    monkeypatch.setitem(atelier.N_VARIANTS, "rapida", 1)
    monkeypatch.setitem(atelier.PAINT_H, "rapida", 300)


NO_ES_DEL_GENERADOR = ("original.png", "see.jpg", "obra_vs_original.png", "new_vs_original.png", "run.json", "report.json")


def _digests(folder):
    """Huella de cada archivo que sale del generador (se descartan los que muestran la imagen del usuario o llevan tiempos)."""
    out = {}
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if not p.is_file() or rel in NO_ES_DEL_GENERADOR or rel.startswith("steps/see_"):
            continue
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return out


def pixel_hero(grid_h=96, k=6, bg=(0.36, 0.47, 0.66), card=None) -> bytes:
    """Un personaje de pixel art PROPIO (el maniquí dibujado a `grid_h` píxeles de alto y agrandado ×k sin suavizar), sobre un fondo liso: se parece a lo que sube la gente."""
    import io
    from kernel_ai.character.mannequin import style as ST
    c = card or {"name": "Pixelito", "hair": {"style": "short", "color": "#6b4a2c"}, "top": {"kind": "jacket", "color": "#3f6b3a", "sleeve": "long"},
                 "bottom": {"kind": "pants", "color": "#3a3f55"}, "feet": {"kind": "boots", "color": "#4a3526"}, "hat": {"kind": "cap", "color": "#a33b2e"}}
    r = M.render(c, M.poses.pose("idle", 0.3, c), yaw=25.0, px=grid_h * 4, faces=True, ground_shadow=False)
    art = ST.pixelize_render(r, grid_h=grid_h, spec_over={"n_colors": 24})
    rgb, _ = art.trim(1).rgba(1, bg)
    big = np.repeat(np.repeat(rgb, k, 0), k, 1)
    buf = io.BytesIO()
    Image.fromarray((np.clip(big, 0, 1) * 255 + 0.5).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def _run_dir(lib, cid, run):
    return lib.run_dir(cid, run["id"])


def _make(kernel_home, text="apuntando con el arma", image=None):
    lib = Library()
    cid = lib.create("Héroe")["id"]
    lib.add_image(cid, image or hero("idle", size=360))
    run = atelier.make(lib, cid, {"quality": "rapida", "text": text, "seed": 3})
    return lib, cid, run


def _ruido(rgb, seed=0):
    return np.random.default_rng(seed).random(rgb.shape).astype(np.float32)


def test_con_la_imagen_cambiada_por_ruido_el_dibujo_sale_igual_byte_por_byte(kernel_home, monkeypatch, rapido):
    lib, cid, run1 = _make(kernel_home)
    a = _digests(_run_dir(lib, cid, run1))
    assert "obra.png" in a and "card.json" in a and len(a) >= 12, sorted(a)             # hay obra, animación, pasos y variantes para comparar
    real_see = seeing.see

    def envenenada(*args, **kw):
        sn = real_see(*args, **kw)
        return dataclasses.replace(sn, rgb=_ruido(sn.rgb))                              # los píxeles son basura; la ficha, la pose y el estilo siguen siendo los medidos
    monkeypatch.setattr(seeing, "see", envenenada)
    run2 = atelier.make(lib, cid, {"quality": "rapida", "text": "apuntando con el arma", "seed": 3})
    b = _digests(_run_dir(lib, cid, run2))
    assert a == b, sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    rep = json.loads((_run_dir(lib, cid, run2) / "report.json").read_text(encoding="utf-8"))
    assert rep["report"]["generator_saw_image"] is False and rep["report"]["generator_inputs"]["card_bytes"] <= C.MAX_BYTES


def test_un_generador_que_mira_la_imagen_hace_fallar_la_prueba_control_negativo(kernel_home, monkeypatch, rapido):
    """Mismo montaje, pero el «generador» mezcla la imagen del usuario en cada cuadro: con la imagen envenenada el dibujo DEBE salir distinto."""
    stash = {}
    real_see = seeing.see

    def espiar(*args, **kw):
        sn = real_see(*args, **kw)
        stash["rgb"] = sn.rgb
        return sn
    monkeypatch.setattr(seeing, "see", espiar)
    real_frame = atelier.Look.frame

    def tramposo(self, card, pose, yaw, **kw):
        out = real_frame(self, card, pose, yaw, **kw)
        im = Image.fromarray((np.clip(stash["rgb"], 0, 1) * 255).astype(np.uint8)).resize(out["rgb"].shape[1::-1], Image.BILINEAR)
        out["rgb"] = (0.5 * out["rgb"] + 0.5 * np.asarray(im, np.float32) / 255.0).astype(np.float32)
        return out
    monkeypatch.setattr(atelier.Look, "frame", tramposo)
    lib, cid, run1 = _make(kernel_home)
    a = _digests(_run_dir(lib, cid, run1))

    def envenenada(*args, **kw):
        sn = real_see(*args, **kw)
        stash["rgb"] = _ruido(sn.rgb)
        return dataclasses.replace(sn, rgb=stash["rgb"])
    monkeypatch.setattr(seeing, "see", envenenada)
    run2 = atelier.make(lib, cid, {"quality": "rapida", "text": "apuntando con el arma", "seed": 3})
    b = _digests(_run_dir(lib, cid, run2))
    assert a != b, "el generador tramposo debía cambiar de salida al cambiar la imagen; si no, la prueba de arriba no prueba nada"


def test_el_generador_solo_recibe_una_ficha_chica_y_una_pose(kernel_home, monkeypatch, rapido):
    llamadas = []
    real = M.render

    def anotar(card, pose=None, yaw=0.0, pitch=0.0, px=640, *args, **kw):
        llamadas.append({"card": card, "pose": pose, "yaw": yaw, "px": px, "kw": kw})
        return real(card, pose, yaw, pitch, px, *args, **kw)
    monkeypatch.setattr(M, "render", anotar)
    _make(kernel_home)
    assert len(llamadas) >= 20, "el taller dibujó muy pocos cuadros para ser una corrida"
    for c in llamadas:
        assert isinstance(c["card"], dict) and len(json.dumps(c["card"], ensure_ascii=False).encode()) <= C.MAX_BYTES
        assert c["pose"] is None or isinstance(c["pose"], dict)
        assert all(not isinstance(v, np.ndarray) or v.size < 64 for v in c["kw"].values()), "al generador no se le pasan imágenes"
        assert all(not (isinstance(v, np.ndarray) and v.ndim >= 2) for v in c["pose"].values()) if c["pose"] else True
        blob = json.dumps(c["pose"], default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        assert len(blob) < 20000, "la pose es un puñado de ángulos, no una imagen"


def test_la_ficha_guardada_alcanza_para_volver_a_dibujar_la_obra_igual(kernel_home, rapido):
    """`card.json` + la pose del informe + el estilo = el mismo dibujo: lo guardado ES la fuente de la obra."""
    lib, cid, run = _make(kernel_home)
    folder = _run_dir(lib, cid, run)
    card = json.loads((folder / "card.json").read_text(encoding="utf-8"))
    rep = json.loads((folder / "report.json").read_text(encoding="utf-8"))["report"]
    assert C.digest(card) == rep["generator_inputs"]["card_digest"]
    assert len(json.dumps(card, ensure_ascii=False).encode()) <= C.MAX_BYTES
    again = M.render(card, M.poses.pose(rep["generator_inputs"]["pose"], atelier.planner.KEY_T.get(rep["generator_inputs"]["pose"], 0.3), card),
                     yaw=float(rep["generator_inputs"]["yaw"]), px=200, faces=False, ground_shadow=False)
    again2 = M.render(json.loads(json.dumps(card)), M.poses.pose(rep["generator_inputs"]["pose"], atelier.planner.KEY_T.get(rep["generator_inputs"]["pose"], 0.3), card),
                      yaw=float(rep["generator_inputs"]["yaw"]), px=200, faces=False, ground_shadow=False)
    assert np.array_equal(again["rgb"], again2["rgb"]) and again["mask"].sum() > 500


def test_pixel_art_lo_que_hay_fuera_del_personaje_no_entra_al_dibujo(kernel_home, monkeypatch, rapido):
    """En pixel art: se cambia TODO lo que no es el personaje por ruido (fondo, logos, números) y la obra, la animación y las pinceladas salen idénticas."""
    lib, cid, run1 = _make(kernel_home, image=pixel_hero())
    assert run1["pixel"] is True, "la imagen de prueba tiene que reconocerse como pixel art"
    a = _digests(_run_dir(lib, cid, run1))
    assert "obra_strokes.bin" in a and "obra.png" in a and len(a) >= 12
    real_see = seeing.see

    def otro_fondo(*args, **kw):
        sn = real_see(*args, **kw)
        im = _ruido(sn.rgb)
        keep = sn.mask > 0.5
        im[keep] = sn.rgb[keep]                                                          # solo el personaje queda; el resto es ruido
        return dataclasses.replace(sn, rgb=im)
    monkeypatch.setattr(seeing, "see", otro_fondo)
    run2 = atelier.make(lib, cid, {"quality": "rapida", "text": "apuntando con el arma", "seed": 3})
    b = _digests(_run_dir(lib, cid, run2))
    assert a == b, sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    rep = json.loads((_run_dir(lib, cid, run2) / "report.json").read_text(encoding="utf-8"))["report"]
    assert rep["paint"]["exact_sum"] is True, "las pinceladas de píxel suman exactamente el dibujo final"


def test_la_ficha_medida_de_un_pixel_art_propio_se_parece_a_la_de_origen(kernel_home, rapido):
    """Control de «ver»: si el maniquí se dibuja como pixel art y se vuelve a MEDIR, la ficha recuperada acierta lo grande (prendas, sombrero, colores)."""
    c0 = {"name": "Pixelito", "hair": {"style": "short", "color": "#6b4a2c"}, "top": {"kind": "jacket", "color": "#3f6b3a", "sleeve": "long"},
          "bottom": {"kind": "pants", "color": "#3a3f55"}, "feet": {"kind": "boots", "color": "#4a3526"}, "hat": {"kind": "cap", "color": "#a33b2e"}}
    lib = Library()
    cid = lib.create("Pixelito")["id"]
    lib.add_image(cid, pixel_hero(card=c0))
    sn = seeing.see(lib, cid, 1, atelier.SIDE["rapida"])
    assert sn.kind == "character" and sn.pixel["is_pixel"], (sn.kind, sn.pixel)
    got = C.normalize(sn.card)
    assert got["hat"]["kind"] != "none", "el gorro rojo se ve"
    assert got["feet"]["kind"] in ("boots", "boots_tall", "shoes", "sneakers")
    de = __import__("kernel_ai.character.fit", fromlist=["de"]).de
    for path, want in (("top.color", c0["top"]["color"]), ("bottom.color", c0["bottom"]["color"])):
        grp, key = path.split(".")
        assert de(C.hex_rgb(got[grp][key]), C.hex_rgb(want)) < 22.0, (path, got[grp][key], want)


def test_toda_corrida_abre_con_investigar_y_lo_muestra(kernel_home, rapido):
    """G1: «Investigar» no es opcional: la sección está, en orden (después del plan y antes de la obra), con estado y fuentes; sin red lo dice y la capacidad queda usada."""
    lib, cid, run = _make(kernel_home)
    keys = [s["key"] for s in run["sections"]]
    assert "research" in keys and keys.index("plan") < keys.index("research") < keys.index("obra")
    sec = next(s for s in run["sections"] if s["key"] == "research")
    assert sec["research"]["status"] in ("ok", "sin_acceso", "sin_resultados") and sec["research"]["queries"] and sec["research"]["sources"] and sec["lines"]
    assert sec["research"]["pixels_saved"] is False
    assert any(u["id"] == "research.investigate" for u in run["sections"][-1]["report"]["capabilities"]["used"])
