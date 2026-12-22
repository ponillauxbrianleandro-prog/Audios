import numpy as np
import pytest

from conftest import make_scene
from kernel_ai.artistic import brush as B, capsule as C, npr, painter as P
from kernel_ai.core.rng import rng
from kernel_ai.evaluation import metrics as M
from kernel_ai.render import builders, sdf
from kernel_ai.vision import color


# ------------------------------------------------------------------ motor de pinceles
def _strokes(n=12, w=96, h=96, seed=0):
    r = rng(seed, "st")
    out = []
    for i in range(n):
        pts = [(float(r.uniform(5, w - 5)), float(r.uniform(5, h - 5))) for _ in range(4)]
        out.append(B.Stroke(pts, float(r.uniform(3, 12)), float(r.uniform(3, 12)), tuple(float(v) for v in r.random(3)),
                            float(r.uniform(.6, 1)), list(B.LIBRARY)[i % len(B.LIBRARY)], seed=i))
    return out


def test_strokes_json_roundtrip_renders_identically():
    st = _strokes()
    img1 = B.render(st, 96, 96)
    st2 = B.strokes_from_json(B.strokes_to_json(st))
    assert np.array_equal(img1, B.render(st2, 96, 96))         # las pinceladas «nacen cuantizadas»: guardar y recargar es exacto


def test_painting_replays_exactly_from_its_strokes_and_json(scene_img):
    out = P.paint_image(scene_img, P.PainterDNA(brush="gouache", n_layers=2, radius_max=0.1, radius_min=0.03, seed=1))
    assert np.array_equal(out.image(), out.replay())
    again = out.replay(strokes=B.strokes_from_json(B.strokes_to_json(out.strokes)))
    assert np.array_equal(out.image(), again)
    # time-lapse: replay(upto=k) es el estado real tras k pinceladas; agregar la pincelada k+1 solo cambia píxeles dentro de su caja
    n = len(out.strokes)
    assert np.array_equal(out.replay(upto=n), out.image()) and np.array_equal(out.replay(upto=0), out.base)
    k = n // 3
    a, b = out.replay(upto=k), out.replay(upto=k + 1)
    st = out.strokes[k]
    pad = max(st.w0, st.w1) * 2 + 4
    xs, ys = [p[0] for p in st.pts], [p[1] for p in st.pts]
    changed = np.argwhere(np.abs(a - b).sum(-1) > 0)
    assert len(changed) > 0
    assert changed[:, 1].min() >= min(xs) - pad and changed[:, 1].max() <= max(xs) + pad
    assert changed[:, 0].min() >= min(ys) - pad and changed[:, 0].max() <= max(ys) + pad


def test_render_deterministic_and_seed_sensitive():
    st = _strokes()
    a, b = B.render(st, 96, 96, seed=3), B.render(st, 96, 96, seed=3)
    assert np.array_equal(a, b)
    assert np.abs(a - B.render(st, 96, 96, seed=4)).max() > 0.005     # el papel/grano cambia con la semilla


@pytest.mark.parametrize("name", list(B.LIBRARY))
def test_every_brush_paints_and_stays_in_gamut(name):
    c = B.Canvas(80, 60, (1, 1, 1))
    c.paint(B.Stroke([(10, 30), (30, 15), (50, 45), (70, 30)], 9, 5, (0.8, 0.1, 0.2), 1.0, name, seed=1))
    img = c.image()
    assert 0.0 <= img.min() and img.max() <= 1.0 and not np.isnan(img).any()
    assert (np.abs(img - 1.0).sum(-1) > 0.05).sum() > 150          # dejó marca visible


def test_brushes_are_visually_distinct():
    imgs = {}
    for name in B.LIBRARY:
        c = B.Canvas(80, 60, (1, 1, 1))
        c.paint(B.Stroke([(10, 30), (30, 15), (50, 45), (70, 30)], 9, 5, (0.2, 0.3, 0.7), 1.0, name, seed=1))
        imgs[name] = c.image()
    names = list(imgs)
    close = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if np.abs(imgs[a] - imgs[b]).mean() < 0.002]
    assert len(close) <= 3, close                               # pocos pares casi idénticos (algunos pinceles son parientes: round_hard/marker)


def test_clip_mask_confines_paint():
    c = B.Canvas(60, 60, (1, 1, 1))
    clip = np.zeros((60, 60), np.float32)
    clip[:, :30] = 1
    c.clip = clip
    c.paint(B.Stroke([(5, 30), (20, 30), (40, 30), (55, 30)], 14, 14, (0, 0, 0), 1.0, "round_hard"))
    img = c.image()
    assert img[:, 33:].min() > 0.99 and img[:, :30].min() < 0.2


def test_svg_export_is_wellformed():
    import xml.etree.ElementTree as ET
    svg = B.to_svg(_strokes(6), 96, 96)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and len(list(root)) >= 7


# ------------------------------------------------------------------ pintor experto
def test_painter_reproduces_scene_better_than_baselines(scene_img):
    dna = P.PainterDNA(brush="oil_bristle", n_layers=3, radius_max=0.09, radius_min=0.02, seed=1)
    out = P.paint_image(scene_img, dna)
    img = out.image()
    ssim_ok = M.ssim(img, scene_img)
    assert ssim_ok > 0.80, ssim_ok
    # control negativo 1: la misma pintura contra OTRA imagen debe parecerse bastante menos
    other = np.roll(scene_img, 55, axis=1)                       # mismo contenido corrido: SSIM debe caer claramente
    assert M.ssim(img, other) < ssim_ok - 0.1
    # control negativo 2: línea base «lienzo vacío» y «color medio» (SSIM lo domina la parte plana, por eso se mira también el ΔE)
    de = lambda x: M.delta_e_stats(x, scene_img)["mean"]
    de_paint = de(img)
    blank, mean_col = np.ones_like(scene_img), np.broadcast_to(scene_img.mean((0, 1)), scene_img.shape).copy()
    assert ssim_ok > M.ssim(blank, scene_img) + 0.03 and ssim_ok > M.ssim(mean_col, scene_img) + 0.03
    assert de_paint < 0.5 * de(mean_col) and de_paint < 0.2 * de(blank)
    # control negativo 3: misma cantidad de pinceladas pero al azar (sin mirar la imagen)
    r = rng(5, "rnd")
    n = len(out.strokes)
    rand = [B.Stroke([(float(r.uniform(0, 160)), float(r.uniform(0, 160))) for _ in range(3)], 8, 8,
                     tuple(float(v) for v in r.random(3)), 1.0, "oil_bristle", seed=i) for i in range(min(n, 400))]
    rimg = B.render(rand, 160, 160)
    assert ssim_ok > M.ssim(rimg, scene_img) + 0.3 and de(rimg) > 3 * de_paint


def test_painter_deterministic_and_budget_respected(scene_img):
    dna = P.PainterDNA(n_layers=2, radius_max=0.1, radius_min=0.04, seed=2)
    a, b = P.paint_image(scene_img, dna), P.paint_image(scene_img, dna)
    assert len(a.strokes) == len(b.strokes) and np.array_equal(a.image(), b.image())
    capped = P.paint_image(scene_img, dna, max_strokes=25)
    assert len(capped.strokes) <= 25 + 2


def test_painter_mask_leaves_outside_untouched(scene_img):
    mask = np.zeros(scene_img.shape[:2], np.float32)
    mask[40:120, 40:120] = 1
    out = P.paint_image(scene_img, P.PainterDNA(n_layers=2, radius_max=0.08, radius_min=0.03, seed=3), mask=mask, bg=(1, 1, 1))
    img = out.image()
    outside = np.ones(mask.shape, bool)
    outside[34:126, 34:126] = False
    assert np.abs(img[outside] - 1.0).max() < 0.06           # afuera del recorte queda el papel (con su textura tenue)
    assert np.abs(img[50:110, 50:110] - 1.0).mean() > 0.05


def test_dna_roundtrip_and_radii():
    d = P.PainterDNA(brush="gouache", n_layers=4, radius_max=0.08, radius_min=0.01, seed=9)
    d2 = P.PainterDNA.from_dict(d.to_dict())
    assert d2 == d
    r = d.radii(200)
    assert len(r) == 4 and r[0] == pytest.approx(16.0) and r[-1] == pytest.approx(2.0) and all(a > b for a, b in zip(r, r[1:]))


# ------------------------------------------------------------------ cápsulas de estilo
def _painted_reference(seed=0):
    return P.paint_image(make_scene(160), P.PainterDNA(brush="oil_bristle", n_layers=3, radius_max=0.09, radius_min=0.02, seed=seed)).image()


def test_capsule_fit_roundtrips_through_text_and_file(tmp_path):
    cap = C.fit([_painted_reference()], "prueba")
    assert cap.palette and cap.mode in ("painterly", "smooth", "flat", "cel", "line", "pixel")
    txt = cap.to_text()
    cap2 = C.StyleCapsule.from_text(txt)
    assert cap2.id == cap.id and cap2.to_dict() == cap.to_dict()
    f = tmp_path / "x.json"
    cap.save(f)
    assert C.StyleCapsule.load(f).id == cap.id
    assert cap.summary_es().startswith("Estilo")


def test_capsule_text_tampering_detected():
    txt = C.fit([_painted_reference()], "x").to_text()
    lines = txt.splitlines()
    lines[2] = lines[2][:5] + ("Z" if lines[2][5] != "Z" else "Y") + lines[2][6:]
    with pytest.raises(ValueError):
        C.StyleCapsule.from_text("\n".join(lines))


def test_capsule_pixel_reference_detected_as_pixel():
    from conftest import make_sprite, upscale
    cap = C.fit([upscale(make_sprite(), 6)], "pixel")
    assert cap.mode == "pixel" and cap.pixel.get("is_pixel") and cap.pixel.get("cell", 0) >= 2


def test_capsule_blend_interpolates():
    a = C.fit([_painted_reference(0)], "a")
    from conftest import make_sprite, upscale
    b = C.fit([upscale(make_sprite(), 6)], "b")
    m0, m1 = C.blend([a, b], [1, 0]), C.blend([a, b], [0, 1])
    assert m0.mode == a.mode and m1.mode == b.mode
    mid = C.blend([a, b], [1, 1])
    assert len(mid.palette) >= 1 and "a" in mid.name and "b" in mid.name
    assert sum(w["weight"] for w in mid.fit_report["blend_of"]) == pytest.approx(1.0)


# ------------------------------------------------------------------ NPR: escena -> pintura en estilo
def test_stylize_applies_palette_and_paints_subject():
    cap = C.fit([_painted_reference()], "estilo")
    scene = builders.humanoid({"pose": "idle", "hair": "short", "outfit": "tunic"})
    out = npr.stylize(scene, cap, size=192, seed=1)
    img = out.image()
    assert img.shape == (192, 192, 3) and 0 <= img.min() and img.max() <= 1
    assert out.mask.sum() > 0.05 * 192 * 192 and out.report["subject_strokes"] > 50
    # el sujeto adopta colores del estilo: ΔE medio a la paleta del estilo baja frente al render neutro (albedo sin mapear)
    base = out.base
    m = out.mask > 0.5
    pal = cap.palette_lab()

    def mean_de(rgb):
        lab = color.rgb_to_oklab(rgb[m])
        return float(np.mean(np.min(np.stack([color.delta_e(lab, p[None]) for p in pal]), 0)))
    assert mean_de(out.target) < mean_de(base["albedo"]) - 1.0


def test_el_resumen_de_una_mezcla_no_tiene_parentesis_vacios_y_las_etiquetas_salen_de_los_promedios():
    import numpy as np
    from kernel_ai.artistic import capsule as C
    from kernel_ai.vision import palette as pal
    assert (pal.key_label(0.75), pal.key_label(0.5), pal.key_label(0.3)) == ("clave alta", "clave media", "clave baja")
    assert (pal.saturation_label(0.2), pal.saturation_label(0.1), pal.saturation_label(0.05), pal.saturation_label(0.01)) == ("muy saturada", "saturada", "apagada", "casi gris")
    clara = C.fit([make_scene(96)], "clara")
    oscura = C.fit([np.clip(make_scene(96) * 0.35, 0, 1)], "oscura")
    assert clara.tone["key"] and oscura.tone["key"] and clara.tone["key"] != oscura.tone["key"]
    mix = C.blend([clara, oscura], [1.0, 1.0], "mezcla")
    assert mix.tone["key"] and mix.tone["saturation"] and "()" not in mix.summary_es() and "(, " not in mix.summary_es() and ", )" not in mix.summary_es()
    assert mix.tone["key"] == pal.key_label(mix.tone["mean_lightness"]), "la clave de la mezcla sale de su luminosidad promedio"
