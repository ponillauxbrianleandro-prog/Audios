import numpy as np
import pytest
from PIL import Image

from conftest import jpeg_roundtrip, make_scene, make_sprite, upscale
from kernel_ai.core.rng import rng
from kernel_ai.vision import color, describe as D, imageio, lighting, palette, pixelgrid, segment, shape


# ------------------------------------------------------------------ color
def test_oklab_roundtrip_and_known_values():
    r = rng(1, "c").random((500, 3)).astype(np.float32)
    back = color.oklab_to_rgb(color.rgb_to_oklab(r))
    assert np.abs(back - r).max() < 2e-3
    white = color.rgb_to_oklab(np.array([1.0, 1.0, 1.0]))
    assert abs(white[0] - 1.0) < 1e-3 and abs(white[1]) < 1e-3 and abs(white[2]) < 1e-3
    black = color.rgb_to_oklab(np.array([0.0, 0.0, 0.0]))
    assert abs(black[0]) < 1e-3
    # negro-blanco debe ser la mayor distancia de luminosidad (ΔE×100 ≈ 100)
    assert 95 < float(color.delta_e(white, black)) < 105
    assert color.rgb_to_hex(color.hex_to_rgb("#3a7bd5")) == "#3a7bd5"


def test_delta_e_symmetric_and_zero():
    a, b = color.rgb_to_oklab(np.array([0.2, 0.5, 0.7])), color.rgb_to_oklab(np.array([0.7, 0.3, 0.1]))
    assert float(color.delta_e(a, a)) == pytest.approx(0.0, abs=1e-6)
    assert float(color.delta_e(a, b)) == pytest.approx(float(color.delta_e(b, a)))


# ------------------------------------------------------------------ imagen segura
@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
def test_decode_limits(tmp_path):
    p = tmp_path / "big.png"
    Image.new("RGB", (9000, 9000), (3, 3, 3)).save(p)            # 81 Mpx > límite de 64 Mpx
    with pytest.raises(imageio.ImageError):
        imageio.load_rgb(p)
    (tmp_path / "x.png").write_bytes(b"no soy una imagen")
    with pytest.raises(imageio.ImageError):
        imageio.load_rgb(tmp_path / "x.png")


def test_load_rgba_alpha_composited():
    im = Image.new("RGBA", (10, 10), (255, 0, 0, 0))
    rgb, a, info = imageio.load_rgba(im)
    assert a.max() == 0 and info["has_alpha"]
    flat, _ = imageio.load_rgb(im)
    assert np.allclose(flat, 1.0)                                # transparente sobre blanco


# ------------------------------------------------------------------ paleta
def test_palette_recovers_three_colors():
    img = np.zeros((90, 90, 3), np.float32)
    img[:, :30], img[:, 30:60], img[:, 60:] = (0.9, 0.1, 0.1), (0.1, 0.8, 0.2), (0.1, 0.2, 0.9)
    img += rng(0, "n").normal(0, 0.01, img.shape).astype(np.float32)
    pal = palette.extract(np.clip(img, 0, 1), k=6)
    assert 3 <= len(pal) <= 4
    got = {p["hex"] for p in pal[:3]}
    want = [color.rgb_to_oklab(np.array(c)) for c in [(0.9, 0.1, 0.1), (0.1, 0.8, 0.2), (0.1, 0.2, 0.9)]]
    for w in want:                                               # cada color verdadero tiene un representante cercano (ΔE < 4)
        assert min(float(color.delta_e(np.array(p["oklab"]), w)) for p in pal) < 4.0
    assert abs(sum(p["weight"] for p in pal) - 1.0) < 1e-4 and len(got) == 3


_BANDS = [(0.42, 0.47, 0.36), (0.47, 0.50, 0.34), (0.55, 0.50, 0.38), (0.50, 0.45, 0.33), (0.38, 0.43, 0.40), (0.60, 0.56, 0.45), (0.33, 0.38, 0.30), (0.52, 0.54, 0.42)]
_RED, _VIOLET = (0.80, 0.18, 0.14), (0.55, 0.30, 0.72)


def _muted_field(noise=0.012, seed=0):
    """Un cuadro apagado: 8 franjas de verdes y ocres (≈ 12 % cada una, ΔE > 3 entre sí) con dos manchas chicas pero vivas: una roja (2 %) y una violeta (2 %).
    Con 8 franjas y una paleta de 6 colores, el presupuesto del agrupamiento por área se gasta entero en el fondo: así pasa en un cuadro real."""
    r = rng(seed, "acc")
    img = np.zeros((200, 200, 3), np.float32)
    for i, c in enumerate(_BANDS):
        img[i * 25:(i + 1) * 25] = c
    img[20:40, 20:40] = _RED                         # 400 px
    img[60:80, 120:140] = _RED                       # 400 px → la roja ocupa 2 %
    img[150:170, 100:140] = _VIOLET                  # 800 px → la violeta ocupa 2 %
    img += r.normal(0, noise, img.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def _near(pal, rgb):
    c = color.rgb_to_oklab(np.array(rgb, np.float32))
    return min(float(color.delta_e(np.array(p["oklab"]), c)) for p in pal)


def test_palette_accents_keep_small_vivid_colors_that_area_clustering_loses():
    img = _muted_field()
    plain = palette.extract(img, k=6)
    rich = palette.extract(img, k=6, accents=3)
    assert _near(rich, _RED) < 4.0 and _near(rich, _VIOLET) < 4.0, "los dos acentos tienen que estar en la paleta"
    assert _near(plain, _RED) > 8.0 and _near(plain, _VIOLET) > 8.0, "control: sin acentos el agrupamiento por área los pierde (si no, esta prueba no prueba nada)"
    acc = [p for p in rich if p.get("accent")]
    assert len(acc) == 2 and all(p["weight"] < 0.05 and p["C"] > 0.08 for p in acc)
    assert abs(sum(p["weight"] for p in rich) - 1.0) < 1e-4, "los pesos siguen sumando 1"
    assert abs(sum(p["weight"] for p in acc) - 0.04) < 0.012, "el peso de los acentos es lo que ocupan de verdad (≈ 2 % + 2 %)"
    assert palette.roles(rich)["accent"] in {p["hex"] for p in acc}
    assert palette.roles(rich)["light"] == palette.roles(plain)["light"] and palette.roles(rich)["dominant"] == palette.roles(plain)["dominant"], "un acento no cambia el papel ni la sombra"
    assert palette.roles(rich)["shadow"] == palette.roles(plain)["shadow"]
    assert not any(p.get("accent") for p in plain), "por omisión (accents=0) no hay acentos: la descripción de sujetos y entornos no cambia"


def test_palette_accents_do_not_invent_colors_where_there_are_none():
    flat = np.clip(np.array(_BANDS[0], np.float32) + rng(1, "n").normal(0, 0.012, (200, 200, 3)).astype(np.float32), 0, 1)
    assert not any(p.get("accent") for p in palette.extract(flat, k=6, accents=3)), "una imagen sin acentos no los inventa"
    gradient = np.dstack([np.tile(np.linspace(0.2, 0.9, 200, dtype=np.float32), (200, 1))] * 3)
    assert not any(p.get("accent") for p in palette.extract(gradient, k=6, accents=3)), "un degradé gris no tiene acentos"
    bands_only = _muted_field(0.012)
    bands_only[:] = 0
    for i, c in enumerate(_BANDS):
        bands_only[i * 25:(i + 1) * 25] = c
    assert not any(p.get("accent") for p in palette.extract(np.clip(bands_only + rng(2, "n").normal(0, 0.012, bands_only.shape).astype(np.float32), 0, 1), k=6, accents=3)), "8 franjas apagadas sin manchas vivas: nada que rescatar"


def test_palette_accents_survive_strong_noise_without_vivid_phantoms():
    acc = [p for p in palette.extract(_muted_field(0.05), k=6, accents=4) if p.get("accent")]
    vivid = [p for p in acc if p["accent"] == "vivid"]
    assert len(vivid) == 2, "con ruido fuerte los dos acentos vivos reales se siguen encontrando"
    assert all(min(_near([p], _RED), _near([p], _VIOLET)) < 7.0 for p in vivid), "y no aparece ningún color vivo inventado por el ruido"
    assert all(p["weight"] < 0.03 and p["C"] < 0.05 for p in acc if p["accent"] == "value"), "lo único que el ruido puede colar es una mota apagada y de poco peso"
    assert all(p["weight"] >= 0.003 for p in acc)


def test_value_accents_catch_the_light_and_dark_notes_the_area_palette_misses():
    """Un cuadro de tonos medios con un cielo claro (6 %) y un hueco muy oscuro (4 %): ninguno de los dos entra en una paleta de 6 por área."""
    img = np.zeros((200, 200, 3), np.float32)
    for i, c in enumerate(_BANDS):
        img[i * 25:(i + 1) * 25] = c
    img[0:12] = (0.82, 0.90, 0.88)                          # cielo: 6 % de la imagen
    img[188:196, 0:100] = (0.06, 0.07, 0.07)                # hueco oscuro: 4 % (8×100 px de 40000)
    img = np.clip(img + rng(3, "n").normal(0, 0.012, img.shape).astype(np.float32), 0, 1)
    plain, rich = palette.extract(img, k=6), palette.extract(img, k=6, accents=4)
    sky, dark = color.rgb_to_oklab(np.array((0.82, 0.90, 0.88), np.float32)), color.rgb_to_oklab(np.array((0.06, 0.07, 0.07), np.float32))
    assert min(float(color.delta_e(np.array(p["oklab"]), sky)) for p in plain) > 8 and min(float(color.delta_e(np.array(p["oklab"]), dark)) for p in plain) > 8, "control: sin acentos no están"
    got = [p for p in rich if p.get("accent") == "value"]
    assert any(float(color.delta_e(np.array(p["oklab"]), sky)) < 5 for p in got) and any(float(color.delta_e(np.array(p["oklab"]), dark)) < 5 for p in got)
    assert max(p["L"] for p in got) > max(p["L"] for p in rich if not p.get("accent")) + 0.08 and min(p["L"] for p in got) < min(p["L"] for p in rich if not p.get("accent")) - 0.08
    assert palette.describe(rich)["value_contrast"] > palette.describe(plain)["value_contrast"] + 0.2, "el rango de valores del resumen ahora es el real"
    assert palette.roles(rich)["light"] == palette.roles(plain)["light"], "pero el «papel» sigue saliendo de los colores de fondo"


# ------------------------------------------------------------------ segmentación
def test_main_object_on_plain_background():
    img = np.ones((200, 200, 3), np.float32) * 0.93
    yy, xx = np.mgrid[0:200, 0:200]
    truth = (xx - 100) ** 2 + (yy - 110) ** 2 < 45 ** 2
    img[truth] = (0.7, 0.15, 0.2)
    out = segment.main_object(img)
    m = out["mask"] > 0.5
    iou = (m & truth).sum() / (m | truth).sum()
    assert iou > 0.93 and out["confidence"] > 0.5 and out["method"] == "border-background"


def test_main_object_uses_alpha():
    rgb = np.ones((50, 50, 3), np.float32)
    a = np.zeros((50, 50), np.float32)
    a[10:40, 20:45] = 1.0
    out = segment.main_object(rgb, a)
    assert out["method"] == "alpha" and abs(out["area_frac"] - a.mean()) < 0.02 and out["kind"] == "measured"


def test_shape_features_distinguish_circle_and_star():
    n = 160
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    circle = np.hypot(xx - 80, yy - 80) < 50
    ang = np.arctan2(yy - 80, xx - 80)
    star = np.hypot(xx - 80, yy - 80) < 30 + 25 * (0.5 + 0.5 * np.cos(5 * ang))
    fc, fs = shape.features(circle.astype(np.float32)), shape.features(star.astype(np.float32))
    assert fc["compactness"] > fs["compactness"] + 0.15
    assert fc["solidity"] > 0.97 and fs["solidity"] < 0.93


# ------------------------------------------------------------------ luz
def test_light_direction_estimated_on_lit_sphere():
    n = 192
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    cx = cy = n / 2
    R = 70.0
    nx, ny = (xx - cx) / R, (yy - cy) / R
    inside = nx ** 2 + ny ** 2 < 1
    nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, 0, 1))
    res = {}
    for az, label in ((315.0, "arriba-izq"), (45.0, "arriba-der")):          # azimut medido desde +x, y hacia ABAJO en imagen
        L = np.array([np.cos(np.radians(az)), np.sin(np.radians(az)), 0.8])
        L /= np.linalg.norm(L)
        sh = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
        img = np.ones((n, n, 3), np.float32) * 0.95
        img[inside] = (0.2 + 0.7 * sh[inside, None]) * np.array([0.9, 0.5, 0.4], np.float32)
        res[label] = lighting.estimate(img, inside.astype(np.float32))
    a1, a2 = res["arriba-izq"]["azimuth_deg"], res["arriba-der"]["azimuth_deg"]
    diff = abs((a1 - a2 + 180) % 360 - 180)
    assert diff > 60, (a1, a2)                                   # luces opuestas en horizontal se distinguen claramente
    assert res["arriba-izq"]["kind"] == "estimated"


# ------------------------------------------------------------------ detección de grilla de píxel (positivos y controles negativos)
SPRITE = make_sprite()


@pytest.mark.parametrize("name,img,cell", [
    ("x6", upscale(SPRITE, 6), 6),
    ("x2", upscale(SPRITE, 2), 2),
    ("x3", upscale(SPRITE, 3), 3),
    ("x10 recortado", upscale(SPRITE, 10)[7:, 3:], 10),
    ("x6 JPEG 85", jpeg_roundtrip(upscale(SPRITE, 6), 85), 6),
    ("x4 JPEG 60", jpeg_roundtrip(upscale(SPRITE, 4), 60), 4),
])
def test_pixelgrid_detects_blocky(name, img, cell):
    d = pixelgrid.detect(img)
    assert d["is_pixel_art"] and d["cell_size"] == cell, (name, d)


def test_pixelgrid_offset_of_cropped_grid():
    d = pixelgrid.detect(upscale(SPRITE, 10)[7:, 3:])
    assert d["offset"] == [7, 3]                                 # [ox, oy]: la grilla empieza a 7 px en y y 3 px en x (ver convención)


def _vector_aa():
    from PIL import ImageDraw
    big = Image.new("RGB", (1200, 1200), (240, 238, 230))
    dr, r = ImageDraw.Draw(big), rng(11, "vec")
    for _ in range(14):
        c = tuple(int(v) for v in r.integers(20, 235, 3))
        x, y = r.integers(100, 1000, 2)
        rr = int(r.integers(40, 200))
        if r.random() < .5:
            dr.ellipse([x, y, x + rr, y + rr], fill=c)
        else:
            dr.polygon([(x, y), (x + rr, y + int(r.integers(-40, 60))), (x + int(rr * .4), y + rr)], fill=c)
    return np.asarray(big.resize((300, 300), Image.LANCZOS), np.float32) / 255


@pytest.mark.parametrize("name,img", [
    ("ruido", rng(5, "noise").random((256, 256, 3)).astype(np.float32)),
    ("escena suave", make_scene(300)),
    ("vector con anti-aliasing", _vector_aa()),
])
def test_pixelgrid_rejects_non_pixel(name, img):
    d = pixelgrid.detect(img)
    assert not d["is_pixel_art"], (name, d)


def test_pixelgrid_dominant_colors_ignores_overlay_noise():
    img = upscale(SPRITE, 4).copy()
    img[:16, :16] = rng(3, "ov").random((16, 16, 3))             # logo con cientos de colores
    d = pixelgrid.detect(img)
    assert d["is_pixel_art"] and d["n_colors_98"] <= 12 < d["n_colors"] + 1


# ------------------------------------------------------------------ describe / estilo
def test_describe_marks_measured_vs_estimated_and_style_guess():
    d = D.describe(upscale(SPRITE, 6))
    assert d["pixel_art"]["kind"] == "measured" and d["pixel_art"]["is_pixel_art"]
    assert d["style_guess"]["kind"] == "estimated" and d["style_guess"]["label"] == "pixel_art"
    d2 = D.describe(make_scene(200))
    assert d2["style_guess"]["label"] != "pixel_art"
    assert d2["palette"]["colors"] if "colors" in d2["palette"] else d2["palette"]


def test_describe_compare_identity_and_difference():
    a = D.describe(make_scene(200))
    b = D.describe(upscale(SPRITE, 5))
    same, diff = D.compare(a, a), D.compare(a, b)
    assert same["palette_delta_e"] < 1e-4 and same["style_vector_l1"] < 1e-6 and same["orientation_hist_distance"] < 1e-6
    assert same["same_style_label"] and same["pixel_art_both"]
    assert diff["palette_delta_e"] > 1.0 and diff["style_vector_l1"] > 0.01
    assert not diff["pixel_art_both"] and not diff["same_style_label"]
    assert diff["style_vector_cosine"] < same["style_vector_cosine"]


# ------------------------------------------------------------------ area_resize: reducir por superficie, sin OpenCV
AREA_CASOS = [(192, 192, 48, 48), (100, 160, 25, 40), (193, 257, 48, 64), (333, 500, 31, 47), (50, 70, 200, 280), (7, 9, 2, 4)]


def test_area_resize_promedia_por_superficie_y_conserva_la_media():
    r = np.random.default_rng(3)
    for h, w, gh, gw in AREA_CASOS:
        img = r.random((h, w, 3), dtype=np.float32)
        out = imageio.area_resize(img, (gw, gh))
        assert out.shape == (gh, gw, 3) and out.dtype == np.float32
        assert abs(float(out.mean()) - float(img.mean())) < 1e-5, "la media se conserva: no se pierde ni se inventa luz"
        assert out.min() >= img.min() - 1e-6 and out.max() <= img.max() + 1e-6, "un promedio no sale del rango de la entrada"
    # relación entera: cada píxel de salida es EXACTAMENTE la media de su bloque 4×4
    img = r.random((16, 24, 3), dtype=np.float32)
    blocks = img.reshape(4, 4, 6, 4, 3).mean(axis=(1, 3))
    assert np.abs(imageio.area_resize(img, (6, 4)) - blocks).max() < 1e-6
    # una imagen lisa sigue lisa y una de 2 dimensiones sigue siendo de 2
    assert np.abs(imageio.area_resize(np.full((37, 53, 3), 0.3, np.float32), (11, 7)) - 0.3).max() < 1e-6
    assert imageio.area_resize(r.random((40, 30), dtype=np.float32), (10, 5)).shape == (5, 10)


def test_area_resize_rechaza_lo_que_no_es_una_imagen_o_un_tamano_imposible():
    for malo in (np.zeros((0, 4, 3), np.float32), np.zeros((8,), np.float32), np.zeros((2, 2, 2, 2), np.float32)):
        with pytest.raises(ValueError, match="imagen"):
            imageio.area_resize(malo, (2, 2))
    for tam in ((0, 4), (4, 0), (-1, 3)):
        with pytest.raises(ValueError, match="tamaño"):
            imageio.area_resize(np.zeros((8, 8, 3), np.float32), tam)


def test_area_resize_es_igual_a_opencv_inter_area_y_la_comparacion_puede_fallar():
    cv2 = pytest.importorskip("cv2", reason="OpenCV no está instalado (es opcional): se omite la comparación; el resto de las pruebas de area_resize no lo necesita")
    r = np.random.default_rng(4)
    peor = 0.0
    for h, w, gh, gw in AREA_CASOS:
        img = r.random((h, w, 3), dtype=np.float32)
        peor = max(peor, float(np.abs(imageio.area_resize(img, (gw, gh)) - cv2.resize(img, (gw, gh), interpolation=cv2.INTER_AREA)).max()))
    assert peor < 1e-5, f"area_resize se aparta de INTER_AREA en {peor:.2e}"
    # control negativo: con otros filtros la misma comparación SÍ da diferencias grandes (si no, esta prueba no probaría nada)
    img = r.random((192, 192, 3), dtype=np.float32)
    ref = cv2.resize(img, (48, 48), interpolation=cv2.INTER_AREA)
    assert np.abs(img[::4, ::4] - ref).max() > 0.1, "vecino más cercano no es un promedio"
    assert np.abs(imageio.resize(img, (48, 48)) - ref).max() > 0.05, "LANCZOS no es un promedio por superficie"


def _sprite_1a1(h=96, w=64):
    """Sprite 1:1 de 10 colores con bordes duros (una figura con casco, torso, piernas y fondo)."""
    pal = np.array([[30, 30, 40], [200, 160, 120], [120, 60, 30], [40, 90, 160], [220, 220, 60], [90, 90, 90], [250, 250, 250], [20, 120, 40], [160, 30, 30], [60, 40, 20]], np.uint8)
    a = np.zeros((h, w, 3), np.uint8) + pal[0]
    rng = np.random.default_rng(3)
    for _ in range(26):
        y, x = int(rng.integers(0, h - 14)), int(rng.integers(0, w - 14))
        a[y:y + int(rng.integers(6, 14)), x:x + int(rng.integers(6, 14))] = pal[int(rng.integers(1, 10))]
    return a


def test_pixelgrid_arte_1a1_con_ruido_jpeg_es_pixel_art_y_el_render_suave_no():
    """G1: la vaquera (1:1, JPEG con 7.498 colores) se detectaba como «no es pixel art». Con control negativo: el mismo sprite desenfocado (render)
    y un degradado no lo son, y los bordes suaves se reflejan en `edge_softness`."""
    import io
    from PIL import Image, ImageFilter
    sp = _sprite_1a1()
    buf = io.BytesIO(); Image.fromarray(sp).save(buf, "JPEG", quality=75)
    jpg = np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"), np.float32) / 255
    assert len(np.unique((jpg * 255).astype(np.uint8).reshape(-1, 3), axis=0)) > 500, "el JPEG tiene que traer ruido (cientos de colores)"
    d = pixelgrid.detect(jpg)
    assert d["is_pixel_art"] and d["cell_size"] == 1 and d["native_resolution"], d
    blur = np.asarray(Image.fromarray(sp).filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255
    db = pixelgrid.detect(blur)
    assert not db["is_pixel_art"], "control negativo: un render suave no es pixel art"
    # arte chico agrandado con suavizado bicúbico (rampas de varios píxeles): tampoco (lo exige también B0-4)
    small = Image.fromarray(_sprite_1a1(40, 40)).quantize(colors=12, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    for k in (3, 4):
        assert not pixelgrid.detect(np.asarray(small.resize((40 * k, 40 * k), Image.BICUBIC), np.float32) / 255)["is_pixel_art"], k
    grad = np.tile(np.linspace(0, 1, 96, dtype=np.float32)[:, None, None], (1, 64, 3))
    assert not pixelgrid.detect(grad)["is_pixel_art"]
    # y con las referencias reales del usuario (si están)
    from pathlib import Path
    refs = Path(__file__).parent / "fixtures" / "refs_usuario"
    if (refs / "img1_pixel_vaquera.jpg").exists():
        vaq = pixelgrid.detect(np.asarray(Image.open(refs / "img1_pixel_vaquera.jpg").convert("RGB"), np.float32) / 255)
        rea = pixelgrid.detect(np.asarray(Image.open(refs / "img2_realista_revolver.jpg").convert("RGB"), np.float32) / 255)
        assert vaq["is_pixel_art"] and vaq["cell_size"] == 1 and not rea["is_pixel_art"]
