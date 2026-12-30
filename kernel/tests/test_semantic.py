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
    assert r.assets and "flurbinosas" in r.unparsed and "zapatillas" in r.unparsed + [e["palabra"] for e in r.entendidas]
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


def test_scenery_props_are_scattered_in_several_copies_and_deterministic():
    from kernel_ai.semantic import factory as F
    env = P.parse("un zorro en el campo con árboles y flores de día").env
    sc, _ = F.build_env(env, 96, seed=3)
    names = [p.name for p in sc.parts]
    assert names.count("trunk") == F.SCATTER["tree"][0] >= 2 and names.count("center") == F.SCATTER["flower"][0] >= 5, "varios árboles y varias flores (la cantidad de la tabla), no uno de cada"
    sc2, _ = F.build_env(env, 96, seed=3)
    assert [p.to_dict() for p in sc.parts] == [p.to_dict() for p in sc2.parts], "determinista en la semilla"
    other, _ = F.build_env(env, 96, seed=4)
    assert [p.to_dict() for p in sc.parts] != [p.to_dict() for p in other.parts], "otra semilla, otro reparto"
    single = F.build_env(P.parse("una casa en el campo").env, 96, seed=3)[0]
    assert [p.name for p in single.parts].count("walls") == 1, "control: lo que no está en SCATTER (la casa) sale una sola vez"

    last_tree = max(i for i, n in enumerate(names) if n == "trunk")
    first_flower = min(i for i, n in enumerate(names) if n == "center")
    assert last_tree < first_flower, "se pinta de lejos a cerca: las flores (más cerca) van después de todos los árboles"
    from kernel_ai.render import sdf
    out = sdf.render_scene(sc, 96)
    assert (out["mask"] > 0.5).mean() > 0.2, "la escena se ve"


# ------------------------------------------------------------------ frases con varios sujetos, plurales y lugar en la misma frase
def test_several_subjects_and_place_in_one_sentence():
    r = P.parse("un caballero con capa roja y un zorro en un bosque de noche")
    assert [(a.kind, a.params.get("species")) for a in r.assets] == [("humanoid", None), ("creature", "fox")]
    assert r.assets[0].colors["cape"] == "#c8332f" and r.env and (r.env.biome, r.env.time) == ("forest", "night")
    en = P.parse("a knight with a red cape and a fox in a forest at night")
    assert [a.kind for a in en.assets] == ["humanoid", "creature"] and en.env.biome == "forest" and en.env.time == "night"
    two = P.parse("un zorro y un gato en la nieve")
    assert [a.params["species"] for a in two.assets] == ["fox", "cat"] and two.env.biome == "snow"


def test_accessories_after_and_stay_with_the_character():
    r = P.parse("un caballero con capa roja y una espada")
    assert len(r.assets) == 1 and r.assets[0].params["held"] == "sword"
    r = P.parse("un caballero con escudo y un arco")
    assert len(r.assets) == 1 and r.assets[0].params["held"] == "bow", "un accesorio no es otro personaje"
    r = P.parse("un caballero y un cofre")
    assert [a.kind for a in r.assets] == ["humanoid", "prop"], "un objeto de verdad sí es otro activo"


def test_plurals_counts_and_scenery_words():
    r = P.parse("dos zorros azules y tres slimes verdes")
    assert [(a.params.get("species") or a.params.get("kind"), a.count) for a in r.assets] == [("fox", 2), ("slime", 3)]
    assert r.assets[0].colors["fur"] == "#3a63c4" and r.assets[1].colors["body"] == "#4e9a46" and not r.unparsed
    assert P.parse("5 monedas doradas").assets[0].count == 5
    assert P.parse("un caballero con 3 espadas").assets[0].count == 1, "la cantidad cuenta al sujeto, no al accesorio"
    r = P.parse("Fondo: bosque oscuro de noche con árboles y rocas")
    assert r.env.props == ["tree", "rock"] and not r.assets and not r.unparsed
    r = P.parse("bosque de noche con cielo rojo")
    assert r.env.colors == {"sky": "#c8332f"} and not r.assets, "el color del cielo no crea un personaje"


def test_unresolved_reference_is_reported_not_invented():
    r = P.parse("un caballero con el estilo de la imagen 9", resolve=lambda n: n in (1, 2))
    assert r.unresolved_refs == [9] and r.style_ref is None


def test_toda_imagen_nombrada_termina_usada_inexistente_o_avisada():
    exists = lambda n: n in (1, 2, 3)
    # «como la imagen 2 y la imagen 9»: la 2 se usa como forma; la 9 NO existe → se informa (antes se perdía en silencio)
    r = P.parse("un zorro en un bosque de noche, como la imagen 2 y la imagen 9", exists)
    assert r.assets[0].refs == {"shape": 2} and r.unresolved_refs == [9] and r.unused_refs == []
    # nombrada y existente pero sin decir qué tomar de ella: se avisa para que la persona lo aclare
    r = P.parse("un caballero con capa roja y la imagen 3", exists)
    assert r.unused_refs == [3] and r.unresolved_refs == []
    # con rol claro no queda nada pendiente
    r = P.parse("un caballero con la forma de la imagen 1 en el estilo de la imagen 2 con los colores de la imagen 3", exists)
    assert r.unused_refs == [] and r.unresolved_refs == [] and r.style_ref == 2 and r.assets[0].refs.get("shape") == 1
    # «#7» también cuenta como mención
    r = P.parse("pintá algo parecido a #7", exists)
    assert r.unresolved_refs == [7]
    # sin función `resolve` no se puede saber si existe: se avisa como «sin rol», no como inexistente
    r = P.parse("un zorro como la imagen 2 y la imagen 9")
    assert r.unresolved_refs == [] and r.unused_refs == [9]
    # control: sin ninguna mención no aparece nada
    r = P.parse("un zorro en un bosque", exists)
    assert r.unused_refs == [] and r.unresolved_refs == []
    assert "unused_refs" in r.to_dict()
