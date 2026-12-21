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
