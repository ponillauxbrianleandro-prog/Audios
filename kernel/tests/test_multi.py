import numpy as np
import pytest

from kernel_ai.render import builders, sdf, world
from kernel_ai.semantic import factory as F, parser as P
from kernel_ai.vision import color, multi


def _render(spec_text, size=256, bg=(0.93, 0.93, 0.9)):
    a = P.parse(spec_text).assets[0]
    out = sdf.render_scene(F.build_scene(a), size)
    m = out["mask"][..., None]
    return out["rgb"] * m + np.asarray(bg, np.float32) * (1 - m), out


def test_recovers_character_colors_from_a_render_with_known_truth():
    img, out = _render("un personaje pelirrojo con túnica verde")
    d = multi.decompose(img)
    ch = d["character"]
    assert d["subject"]["found"] and ch["kind_guess"] == "humanoid"
    de = lambda a, b: float(color.delta_e(color.rgb_to_oklab(color.hex_to_rgb(a)), color.rgb_to_oklab(color.hex_to_rgb(b))))
    # la túnica verde pintada (rol cloth_a): el color del torso estimado queda cerca del real (±sombreado)
    assert de(ch["colors"]["outfit"], "#4e9a46") < 14
    assert de(ch["colors"]["hair"], "#b5471f") < 16
    assert d["kind"] == "estimated" and "limits" in d


def test_creature_and_prop_guesses_are_plausible():
    img, _ = _render("un zorro azul")
    d = multi.decompose(img)
    assert d["character"]["kind_guess"] in ("creature", "prop")          # forma ancha: nunca «humanoid»
    img2, _ = _render("una roca")
    assert multi.decompose(img2)["character"]["kind_guess"] != "humanoid"


def test_environment_split_and_horizon_on_synthetic_landscape():
    h = w = 200
    img = np.zeros((h, w, 3), np.float32)
    img[:120] = (0.55, 0.75, 0.95)
    img[120:] = (0.35, 0.62, 0.3)
    d = multi.decompose(img)
    env = d["environment"]
    assert env["horizon_y"] is not None and abs(env["horizon_y"] - 0.6) < 0.08
    assert env["biome_guess"] in ("meadow", "forest") and env["biome_confidence"] > 0.3
    top, bot = color.hex_to_rgb(env["top_colors"][0]), color.hex_to_rgb(env["bottom_colors"][0])
    assert top[2] > bot[2] + 0.2 and bot[1] > bot[0]                   # cielo más azul que el suelo; suelo verdoso
    # control negativo: una imagen de un solo color no tiene horizonte
    assert multi.decompose(np.full((120, 120, 3), 0.5, np.float32))["environment"]["horizon_y"] is None


def test_light_direction_flows_through_and_is_flagged_reliable_only_when_coherent():
    img, _ = _render("un personaje con túnica roja")
    d = multi.decompose(img)
    assert "azimuth_deg" in d["lighting"] and isinstance(d["lighting"]["reliable"], bool)
    flat = np.full((120, 120, 3), 0.6, np.float32)
    assert not multi.decompose(flat)["lighting"]["reliable"] and not multi.decompose(flat)["subject"]["found"]


def test_drafts_become_buildable_specs():
    img, _ = _render("un caballero con capa roja")
    d = multi.decompose(img)
    spec = multi.to_asset_spec(d)
    assert spec and spec.notes and spec.kind in ("humanoid", "creature", "blob", "prop")
    sc = F.build_scene(spec)
    assert (sdf.render_scene(sc, 64)["mask"] > .5).sum() > 100
    env = multi.to_env_spec(d)
    assert env is not None
