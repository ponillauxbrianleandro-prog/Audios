import pytest

from kernel_ai.semantic import parser as P


def test_hero_with_colors_and_accessories_es():
    r = P.parse("Un personaje principal pelirrojo con capa azul y espada")
    a = r.assets[0]
    assert a.kind == "humanoid" and a.role == "main" and a.params["held"] == "sword" and a.params.get("cape") is True
    assert a.colors["hair"] == "#b5471f" and a.colors["cape"] == "#3a63c4"


def test_english_adjective_before_noun():
    a = P.parse("a knight with a red cape and blue helmet").assets[0]
    assert a.params["outfit"] == "armor" and a.params["hat"] == "helmet" and a.colors["cape"] == "#c8332f" and a.colors["hat"] == "#3a63c4"


def test_creature_blob_and_prop_kinds():
    r = P.parse("un zorro azul. un slime verde. un cofre dorado")
    kinds = [(a.kind, a.params.get("species") or a.params.get("kind")) for a in r.assets]
    assert kinds == [("creature", "fox"), ("blob", "slime"), ("prop", "chest")]
    assert r.assets[0].colors["fur"] == "#3a63c4" and r.assets[1].colors["body"] == "#4e9a46"


def test_roles_and_counts():
    r = P.parse("tres enemigos slime, un jefe oso")
    assert r.assets[0].count == 3 and r.assets[0].role == "enemy" and r.assets[1].role == "boss" and r.assets[1].params["species"] == "bear"


def test_references_resolved_against_existing_images():
    exists = lambda n: n in (1, 2, 3)
    r = P.parse("Hacé un mago como la imagen 2, en el estilo de la imagen 1, con los colores de la imagen 3", resolve=exists)
    a = r.assets[0]
    assert r.style_ref == 1 and a.refs == {"style": 1, "shape": 2, "palette": 3} and not r.unresolved_refs
    r2 = P.parse("un caballero como la imagen 7", resolve=exists)
    assert r2.unresolved_refs == [7] and "imagen 7" in " ".join(r2.assets[0].notes) if r2.assets else True


def test_environment_and_platform():
    r = P.parse("Fondo: bosque oscuro de noche con árboles. Es para Roblox")
    assert r.env and r.env.biome == "forest" and r.env.time == "night" and "dark" in r.env.mood and r.platform == "roblox"


def test_unknown_words_are_reported_not_invented():
    r = P.parse("un caballero con zapatillas flurbinosas")
    assert r.assets and "flurbinosas" in r.unparsed and "zapatillas" in r.unparsed
    assert not r.assets[0].params.get("outfit") == "flurbinosas"


def test_pose_and_build_and_hair():
    a = P.parse("una aventurera fornida con pelo largo saltando").assets[0]
    assert a.params["build"] == "stocky" and a.params["hair"] == "long" and a.params["pose"] == "jump"


def test_empty_or_irrelevant_text_gives_empty_request():
    r = P.parse("hola, cómo estás")
    assert not r.assets and r.env is None


# ------------------------------------------------------------------ AssetSpec -> Scene
def test_factory_builds_every_kind_and_applies_colors():
    from kernel_ai.render import sdf
    from kernel_ai.semantic import factory as F
    from kernel_ai.vision import color
    r = P.parse("un caballero pelirrojo con capa azul. un zorro azul. un slime verde. un cofre dorado")
    for a in r.assets:
        sc = F.build_scene(a)
        out = sdf.render_scene(sc, 96)
        assert (out["mask"] > .5).sum() > 150, a.kind
    hero = F.build_scene(r.assets[0])
    assert hero.palette["hair"] == "#b5471f" and hero.palette["cape"] == "#3a63c4" and any(p.name == "cape" and p.role == "cape" for p in hero.parts)
    fox = F.build_scene(r.assets[1])
    assert fox.palette["fur"] == "#3a63c4"
    slime = sdf.render_scene(F.build_scene(r.assets[2]), 96)
    m = slime["mask"] > .5
    lab = color.rgb_to_oklab(slime["albedo"][m].mean(0))
    assert float(color.delta_e(lab, color.rgb_to_oklab(color.hex_to_rgb("#4e9a46")))) < 3.0


def test_environment_changes_with_time_and_biome():
    from kernel_ai.semantic import factory as F
    day = F.build_env(P.parse("bosque de día").env, 64)
    night = F.build_env(P.parse("bosque de noche").env, 64)
    desert = F.build_env(P.parse("desierto").env, 64)
    assert night[1].mean() < day[1].mean() * 0.6                      # el cielo nocturno es bastante más oscuro
    assert abs(desert[1][0, 0] - day[1][0, 0]).max() > 0.1             # el desierto no tiene el cielo del bosque
    assert len(day[0].parts) > 5
