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


_FIELD_BANDS = [(0.42, 0.47, 0.36), (0.47, 0.50, 0.34), (0.55, 0.50, 0.38), (0.50, 0.45, 0.33), (0.38, 0.43, 0.40), (0.60, 0.56, 0.45), (0.33, 0.38, 0.30),
                (0.52, 0.54, 0.42), (0.45, 0.40, 0.30), (0.58, 0.60, 0.50)]


def _field_with_accent(accent, seed=0):
    """Diez franjas apagadas (≈ 10 % cada una) y dos manchas vivas de un color (≈ 4,5 % en total): el color vivo solo se rescata como acento."""
    img = np.zeros((160, 160, 3), np.float32)
    for i, c in enumerate(_FIELD_BANDS):
        img[i * 16:(i + 1) * 16] = c
    img[10:34, 10:34] = accent
    img[100:124, 90:114] = accent
    return np.clip(img + rng(seed, "f").normal(0, 0.01, img.shape).astype(np.float32), 0, 1)


def _has(cap, rgb, accent_only=False, tol=4.0):
    c = color.rgb_to_oklab(np.array(rgb, np.float32))
    return any(float(color.delta_e(np.array(p["oklab"]), c)) < tol and (p.get("accent") or not accent_only) for p in cap.palette)


def test_capsule_keeps_the_small_vivid_colors_of_the_reference():
    red, blue = (0.80, 0.18, 0.14), (0.15, 0.35, 0.85)
    a, b = C.fit([_field_with_accent(red)], "a"), C.fit([_field_with_accent(blue, 1)], "b")
    assert _has(a, red, accent_only=True), "el rojo, que el agrupamiento por área pierde, queda como acento"
    assert _has(b, blue), "el azul queda en la paleta (como color principal o como acento)"
    assert not _has(a, blue) and not _has(b, red), "control: cada cápsula conserva solo lo suyo"
    assert all(sum(p["weight"] for p in cap.palette) == pytest.approx(1.0, abs=1e-4) for cap in (a, b))


def test_accents_stay_out_of_pixel_art_palettes_and_out_of_the_paper_color():
    img = _field_with_accent((0.80, 0.18, 0.14))
    img[:5] = (0.82, 0.90, 0.88)                                                   # un cielo muy claro (3 %): acento de valor, nunca «papel»
    painterly = C.fit([img], "p", mode="painterly")
    sky = [p for p in painterly.palette if p.get("accent") == "value" and p["L"] > 0.85]
    assert sky, "control: en un estilo de trazos el cielo claro queda como acento de valor"
    assert painterly.paper != sky[0]["hex"], "el papel no sale de un acento (sería un cielo azulado como lienzo de todo el estilo)"
    pixel = C.fit([img], "q", mode="pixel")
    assert not any(p.get("accent") for p in pixel.palette), "el pixel art tiene una paleta cerrada: sin acentos"
    assert sum(p["weight"] for p in pixel.palette) == pytest.approx(1.0, abs=1e-4)


def test_paper_color_ignores_accent_lights_but_takes_a_real_light_background():
    dark = {"hex": "#54614c", "L": 0.47, "weight": 0.9}
    sky_accent = {"hex": "#d1e6e0", "L": 0.91, "weight": 0.03, "accent": "value"}
    descs = lambda *cols: [{"subject": {"background_uniformity": 0.1}, "palette": {"roles": {}, "colors": list(cols)}}]
    assert C._paper_color(descs(dark, sky_accent)) == "#f4efe6", "solo un acento claro: se usa el papel por omisión"
    assert C._paper_color(descs(dark, {**sky_accent, "accent": None, "weight": 0.2})) == "#d1e6e0", "control: el mismo color, si es un color de fondo, sí es el papel"


def _entry(rgb, weight, accent=False):
    lab = color.rgb_to_oklab(np.array(rgb, np.float32))
    lch = color.to_oklch(lab)
    e = {"hex": color.rgb_to_hex(np.array(rgb, np.float32)), "oklab": [float(x) for x in lab], "weight": weight, "L": float(lch[0]), "C": float(lch[1]), "h": float(lch[2])}
    return {**e, "accent": True} if accent else e


def test_blend_mixes_accents_by_weight_and_ignores_the_ones_with_weight_zero():
    red, blue = (0.80, 0.18, 0.14), (0.15, 0.35, 0.85)
    a, b = C.fit([_painted_reference(0)], "a"), C.fit([_painted_reference(1)], "b")
    a.palette = [_entry((0.42, 0.47, 0.36), 0.5), _entry((0.55, 0.50, 0.38), 0.46), _entry(red, 0.04, True)]
    b.palette = [_entry((0.33, 0.38, 0.30), 0.55), _entry((0.60, 0.56, 0.45), 0.41), _entry(blue, 0.04, True)]
    mid = C.blend([a, b], [1, 1])
    assert _has(mid, red, accent_only=True) and _has(mid, blue, accent_only=True), "la mezcla 50/50 trae los dos acentos"
    assert sum(p["weight"] for p in mid.palette) == pytest.approx(1.0, abs=1e-4)
    only_a = C.blend([a, b], [1, 0])
    assert _has(only_a, red, accent_only=True) and not _has(only_a, blue), "control: con peso 0 los acentos de esa cápsula NO entran"
    assert all(p["weight"] > 0 for p in only_a.palette) and sum(p["weight"] for p in only_a.palette) == pytest.approx(1.0, abs=1e-4)

    def acc_weight(cap, rgb):
        c = color.rgb_to_oklab(np.array(rgb, np.float32))
        return sum(p["weight"] for p in cap.palette if p.get("accent") and float(color.delta_e(np.array(p["oklab"]), c)) < 4)

    mostly_b = C.blend([a, b], [1, 3])
    assert acc_weight(mostly_b, blue) > acc_weight(mostly_b, red) > 0, "con pesos 1:3 el acento de b pesa más que el de a"
    assert _has(C.StyleCapsule.from_text(mid.to_text()), red, accent_only=True), "el acento sobrevive a guardar y pegar la cápsula como texto"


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


# ------------------------------------------------------------------ color roto (superficie trabajada)
def _cap_with_flat(flat, mode=None):
    cap = C.fit([_painted_reference()], "x", mode=mode)
    cap.stroke["stats"]["flat_fraction"] = flat
    return cap


def _local_std(img, k=5):
    from scipy import ndimage as ndi
    g = img.mean(-1)
    mu = ndi.uniform_filter(g, k)
    return float(np.sqrt(np.maximum(ndi.uniform_filter(g * g, k) - mu * mu, 0)).mean())


def test_texture_richness_comes_from_the_measured_flat_fraction_and_the_mode():
    assert npr.texture_richness(_cap_with_flat(0.15, "painterly")) == 1.0
    assert npr.texture_richness(_cap_with_flat(0.75, "painterly")) == 0.0
    assert 0.3 < npr.texture_richness(_cap_with_flat(0.35, "smooth")) < 0.7
    assert npr.texture_richness(_cap_with_flat(0.15, "flat")) == 0.0 and npr.texture_richness(_cap_with_flat(0.15, "cel")) == 0.0, "control: un estilo plano nunca se rompe, aunque la medida diga otra cosa"
    cap = _cap_with_flat(0.15, "painterly")
    cap.stroke["stats"].pop("flat_fraction")
    assert npr.texture_richness(cap) == 0.0, "sin la medida no se inventa"


def test_broken_color_adds_detail_within_a_cap_and_keeps_the_rest_untouched():
    cap = _cap_with_flat(0.15, "painterly")
    img = np.full((120, 160, 3), (0.62, 0.78, 0.86), np.float32)                 # un cielo liso
    assert npr.broken_color(img, cap, amount=0.0) is img, "amount 0 no toca nada"
    a = npr.broken_color(img, cap, amount=0.3, scale=8.0, seed=1)
    assert np.array_equal(a, npr.broken_color(img, cap, amount=0.3, scale=8.0, seed=1)), "determinista"
    assert not np.array_equal(a, npr.broken_color(img, cap, amount=0.3, scale=8.0, seed=2)), "otra semilla, otro dibujo"
    assert _local_std(img) < 1e-6 < _local_std(a), "un fondo liso gana detalle fino"
    weak, strong = npr.broken_color(img, cap, amount=0.1, scale=8.0, seed=1), npr.broken_color(img, cap, amount=0.5, scale=8.0, seed=1)
    assert _local_std(weak) < _local_std(a) < _local_std(strong), "más cantidad, más detalle"
    for amount, out in ((0.1, weak), (0.3, a), (0.5, strong)):                   # el desvío (ΔE) está acotado por la cantidad: ≤ 24·amount del tope + 5·amount del valor + cuantización
        de = color.delta_e(color.rgb_to_oklab(out), color.rgb_to_oklab(img))
        assert float(de.max()) <= 29.0 * amount + 1.5 and float(de.max()) >= 0.35 * 24.0 * amount, f"amount {amount}: el tope se respeta y el efecto existe (máx. ΔE {float(de.max()):.1f})"
    pal = cap.palette_lab()
    near = lambda x: float(np.mean(np.min(np.stack([color.delta_e(color.rgb_to_oklab(x).reshape(-1, 3), p[None]) for p in pal]), 0)))
    assert near(strong) < near(img), "los colores se desvían HACIA la paleta del estilo"
    m = np.zeros(img.shape[:2], np.float32)
    m[30:90, 40:120] = 1
    inside = npr.broken_color(img, cap, amount=0.4, scale=8.0, seed=1, mask=m)
    assert np.array_equal(inside[m == 0], img[m == 0]) and not np.array_equal(inside[m == 1], img[m == 1]), "la máscara se respeta"


def test_a_textured_style_paints_a_richer_backdrop_and_a_painted_backdrop_is_not_broken_twice():
    cap = _cap_with_flat(0.15, "painterly")
    scene = builders.humanoid({"pose": "idle", "hair": "short", "outfit": "tunic"})
    sky = np.full((160, 160, 3), (0.62, 0.78, 0.86), np.float32)
    rich = npr.stylize(scene, cap, size=160, bg=sky, painted_bg=True, seed=1, shadow=False)
    plain = npr.stylize(scene, cap, size=160, bg=sky, painted_bg=True, seed=1, shadow=False, broken=0.0, broken_bg=0.0)
    far = ndi_far(rich.mask, 8)
    assert _bg_std(rich, far) > 1.4 * _bg_std(plain, far), "el cielo de un estilo trabajado sale con más toques que el de la prueba sin color roto"
    flat_cap = _cap_with_flat(0.75, "painterly")
    flat = npr.stylize(scene, flat_cap, size=160, bg=sky, painted_bg=True, seed=1, shadow=False)
    ref = npr.stylize(scene, flat_cap, size=160, bg=sky, painted_bg=True, seed=1, shadow=False, broken=0.0, broken_bg=0.0)
    assert np.array_equal(flat.image(), ref.image()), "control: con un estilo liso `broken=None` no cambia nada respecto de apagarlo"
    done = np.clip(rich.image(), 0, 1)                                            # un fondo YA pintado entra como lienzo: no se le rompe el color otra vez
    over = npr.stylize(scene, cap, size=160, bg=done, painted_bg=False, seed=2, shadow=False)
    assert np.allclose(over.image()[far], done[far], atol=1.5 / 255), "fuera del sujeto el fondo ya pintado queda igual"


def ndi_far(mask, px):
    from scipy import ndimage as ndi
    return ndi.distance_transform_edt(mask < 0.5) > px


def _bg_std(out, far):
    from scipy import ndimage as ndi
    g = out.image().mean(-1)
    mu = ndi.uniform_filter(g, 5)
    return float(np.sqrt(np.maximum(ndi.uniform_filter(g * g, 5) - mu * mu, 0))[far].mean())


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
