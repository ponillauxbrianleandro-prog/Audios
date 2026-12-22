"""Generador de juegos «coleccionista»: GameSpec, contenido/tema/textos deterministas, exportador Rojo y verificación con las herramientas reales."""
import itertools
import json
import random
import shutil
import subprocess

import numpy as np
import pytest

from kernel_ai.game import collector, rojo
from kernel_ai.game.spec import GameSpec
from kernel_ai.vision import color

PALETTE = ["#e0a85a", "#3b2f55", "#f6ecd0", "#7ab8a0", "#c0553a"]


def spec(**kw) -> GameSpec:
    base = dict(name="Jardín de Luz", seed=7, palette=PALETTE, style_name="prueba")
    base.update(kw)
    return GameSpec(**base)


# ───────────────────────────────────────────────────────────── GameSpec
def test_spec_valida_por_defecto_y_viaja_como_json():
    s = spec()
    assert s.validate() == []
    back = GameSpec.from_dict(json.loads(json.dumps(s.to_dict())))
    assert back == s
    # claves desconocidas (de una versión futura) no rompen la lectura
    assert GameSpec.from_dict({**s.to_dict(), "campo_nuevo": 1}) == s


@pytest.mark.parametrize("campo, valor", [("name", "  "), ("name", "x" * 61), ("archetype", "carreras"), ("lang", "fr"), ("platform", "playstation"),
                                          ("palette", ["rojo"]), ("palette", ["#12345"]), ("palette", [{"color": "#ffffff"}]), ("codes", [{"code": "ab", "reward": {}}]),
                                          ("codes", [{"code": "VALIDO", "reward": "mucho"}])])
def test_spec_rechaza_valores_invalidos(campo, valor):
    errs = spec(**{campo: valor}).validate()
    assert errs, f"{campo}={valor!r} debería ser inválido"
    assert any(campo in e for e in errs)


def test_exportar_o_generar_con_spec_invalida_falla_con_mensaje(tmp_path):
    with pytest.raises(ValueError, match="lang"):
        collector.generate(spec(lang="fr"))
    with pytest.raises(ValueError, match="platform"):
        rojo.export_collector(spec(platform="atari"), tmp_path / "x")
    assert not (tmp_path / "x").exists(), "no debe crear nada si la especificación es inválida"


def test_afinado_rechaza_claves_y_formas_desconocidas():
    assert any("rebirthGrwoth" in e for e in spec(tuning={"rebirthGrwoth": 5}).validate()), "una errata en el afinado no puede ignorarse en silencio"
    assert any("zoneCost" in e for e in spec(tuning={"zoneCost": [0, 1, 2]}).validate()), "una lista con otra longitud rompería el contenido"
    assert any("rebirthBase" in e for e in spec(tuning={"rebirthBase": "mucho"}).validate())
    assert spec(tuning={"rebirthBase": 30000, "zoneCost": [0, 1, 2, 3]}).validate() == []


# ───────────────────────────────────────────────────────────── determinismo y variación
def test_generar_es_determinista_byte_a_byte():
    a, b = collector.generate(spec()), collector.generate(spec())
    assert a == b and set(a) == {"src/shared/Content.luau", "src/shared/Theme.luau", "src/shared/Strings.luau", "src/shared/AssetIds.luau"}
    assert all(t.startswith("--!nocheck") for t in a.values())


def test_otra_semilla_o_paleta_o_idioma_cambian_lo_que_corresponde():
    base = collector.generate(spec())
    assert collector.generate(spec(seed=8))["src/shared/Content.luau"] != base["src/shared/Content.luau"], "la semilla cambia nombres/genomas/trazado"
    otra = collector.generate(spec(palette=["#2255cc", "#ffffff", "#101820"]))
    assert otra["src/shared/Theme.luau"] != base["src/shared/Theme.luau"], "la paleta cambia el tema"
    assert otra["src/shared/Strings.luau"] == base["src/shared/Strings.luau"], "la paleta no toca los textos"
    en = collector.generate(spec(lang="en"))
    assert en["src/shared/Content.luau"] != base["src/shared/Content.luau"] and en["src/shared/Theme.luau"] == base["src/shared/Theme.luau"]
    assert en["src/shared/Strings.luau"] == base["src/shared/Strings.luau"], "Strings lleva ambos idiomas"


def test_contenido_es_de_un_solo_idioma_y_textos_tienen_ambos_con_las_mismas_claves():
    es, en = collector.build_content(spec()), collector.build_content(spec(lang="en"))
    assert es["lang"] == "es" and en["lang"] == "en"
    assert [z["id"] for z in es["zones"]] == [z["id"] for z in en["zones"]], "los ids no dependen del idioma"
    assert es["zones"][0]["name"] != en["zones"][0]["name"]
    st = collector.build_strings(spec())
    assert set(st["es"]) == set(st["en"])
    assert set(st["es"]["err"]) == set(st["en"]["err"])


def test_afinado_cambia_la_economia_y_nada_mas():
    base = collector.build_content(spec())
    fuerte = collector.build_content(spec(tuning={"rebirthBase": 99000, "zoneCost": [0, 9000, 99000, 999000]}))
    assert fuerte["rebirth"]["baseCoins"] == 99000 and base["rebirth"]["baseCoins"] != 99000
    assert [z["unlock"]["coins"] for z in fuerte["zones"]] == [0, 9000, 99000, 999000]
    assert [w["id"] for w in fuerte["wisps"]] == [w["id"] for w in base["wisps"]]


# ───────────────────────────────────────────────────────────── tema: legibilidad garantizada para cualquier paleta
def test_contraste_de_la_interfaz_con_paletas_al_azar():
    r = random.Random(11)
    peor = {}
    for _ in range(120):
        pal = ["#%06x" % r.randrange(1 << 24) for _ in range(r.randint(1, 6))]
        t = collector.build_theme(spec(palette=pal))
        u = t["ui"]
        pares = {"texto/panel": (u["text"], u["panel"], 7), "texto/panel2": (u["text"], u["panel2"], 7), "texto/fondo": (u["text"], u["bg"], 7), "sub/panel": (u["sub"], u["panel"], 4.5),
                 "bueno/panel": (u["good"], u["panel"], 4.5), "texto/principal": (u["text"], u["accent"], 3.5), "texto/alterno": (u["text"], u["accent2"], 3.5),
                 "texto/peligro": (u["text"], u["bad"], 3.5)}
        for z, c in t["zones"].items():
            pares[f"acento {z}/panel"] = (c["accent"], u["panel"], 4.5)
        for k, (a, b, minimo) in pares.items():
            ratio = collector.contrast(a, b)
            peor[k] = min(peor.get(k, 99), ratio)
            assert ratio >= minimo, f"{k}: {ratio:.2f} < {minimo} con la paleta {pal}"
    assert len(peor) >= 11


def test_control_negativo_del_contraste():
    """El verificador de contraste tiene que poder fallar: blanco sobre blanco es 1:1, blanco sobre negro 21:1."""
    assert collector.contrast([255, 255, 255], [255, 255, 255]) == pytest.approx(1.0)
    assert collector.contrast([255, 255, 255], [0, 0, 0]) == pytest.approx(21.0)


def _lch(rgb):
    """[r, g, b] 0–255 → (L, C, h) en OKLCH, con h en grados."""
    lab = color.rgb_to_oklab(np.asarray(rgb, np.float32) / 255.0)
    L, C, h = (float(v) for v in color.to_oklch(lab))
    return L, C, h


def _coste(hues, asignacion):
    return sum(abs(collector._hdiff(hues[asignacion[i]], collector.ZONE_HUE_ANCHOR[z])) for i, z in enumerate(collector.ZONE_IDS))


def test_cada_zona_suena_a_lo_que_es_y_sigue_siendo_de_la_paleta():
    """Un prado se lee como prado aunque la paleta sea de otro color: las cuatro rotaciones del matiz de la paleta se reparten entre las zonas de la mejor manera posible
    (probado contra las 24 permutaciones) y se acercan a medias a su ancla. Con control: la asignación en orden fijo (la de antes) es peor en algunos matices."""
    pull = collector.ZONE_HUE_PULL
    mejora = 0.0
    for h0 in range(0, 360, 5):
        hs = collector.zone_hues(h0)
        rot = [h0 % 360.0, (h0 + 75.0) % 360.0, (h0 + 185.0) % 360.0, (h0 + 270.0) % 360.0]
        usadas = set()
        for z, h in hs.items():
            # cada matiz está en el segmento entre UNA rotación de la paleta y el ancla de su zona, a la fracción `pull`
            j = [i for i, r in enumerate(rot) if abs(collector._hdiff(h, r) - pull * collector._hdiff(collector.ZONE_HUE_ANCHOR[z], r)) < 1e-6]
            assert j, f"el matiz de {z} con h0={h0} no sale de ninguna rotación de la paleta"
            usadas.add(j[0])
            assert abs(collector._hdiff(h, collector.ZONE_HUE_ANCHOR[z])) <= 45.0, f"{z} con h0={h0} quedó lejos de lo que debe sonar"
        assert len(usadas) == 4, f"las cuatro zonas tienen que salir de cuatro rotaciones distintas (h0={h0})"
        valores = sorted(hs.values())
        assert min((valores[(i + 1) % 4] - valores[i]) % 360.0 for i in range(4)) >= 60.0, f"zonas con matices casi iguales (h0={h0})"
        mejor = min(_coste(rot, p) for p in itertools.permutations(range(4)))
        elegido = sum(abs(collector._hdiff(rot[[i for i, r in enumerate(rot) if abs(collector._hdiff(hs[z], r) - pull * collector._hdiff(collector.ZONE_HUE_ANCHOR[z], r)) < 1e-6][0]], collector.ZONE_HUE_ANCHOR[z])) for z in collector.ZONE_IDS)
        assert elegido == pytest.approx(mejor), f"la asignación de h0={h0} no es la mejor de las 24"
        mejora = max(mejora, _coste(rot, (0, 1, 2, 3)) - mejor)
    assert mejora > 90.0, "control: en algún matiz el orden fijo tiene que ser claramente peor, si no el reparto no aporta nada"


def test_el_color_del_mundo_no_se_apaga_con_una_paleta_gris_pero_la_interfaz_la_sigue():
    gris = collector.build_theme(spec(palette=["#808080", "#7a7a7a"]))
    viva = collector.build_theme(spec(palette=["#e0204a", "#20b0e0", "#f0c020"]))
    assert _lch(gris["zones"]["meadow"]["ground"])[1] >= 0.09, "el prado no puede quedar casi gris"
    assert _lch(viva["zones"]["meadow"]["ground"])[1] > _lch(gris["zones"]["meadow"]["ground"])[1] - 1e-6, "una paleta viva no puede dar un mundo más apagado que una gris"
    assert _lch(gris["ui"]["panel"])[1] < _lch(viva["ui"]["panel"])[1], "la interfaz sí sigue a la paleta (control: el piso es solo para el mundo)"


def test_el_cielo_es_luminoso_y_el_resplandor_calido_con_cualquier_paleta():
    r = random.Random(23)
    for _ in range(80):
        pal = ["#%06x" % r.randrange(1 << 24) for _ in range(r.randint(1, 6))]
        a = collector.build_theme(spec(palette=pal))["lighting"]["Atmosphere"]
        L, C, _ = _lch(a["Color"])
        assert L >= 0.80 and C >= 0.03, f"cielo apagado {L:.2f}/{C:.3f} con {pal}"
        L, C, _ = _lch(a["Decay"])
        assert 0.66 <= L <= 0.78 and C >= 0.07, f"resplandor apagado {L:.2f}/{C:.3f} con {pal}"
    # una paleta gris da un cielo azulado, no el color del barro (con la fórmula anterior el matiz era el de la paleta: 75°)
    gris = collector.build_theme(spec(palette=["#808080"]))["lighting"]["Atmosphere"]
    assert 170.0 <= _lch(gris["Color"])[2] <= 260.0


def test_los_cristales_tienen_color_con_cuerpo_distinto_del_color_de_texto():
    r = random.Random(29)
    for _ in range(60):
        pal = ["#%06x" % r.randrange(1 << 24) for _ in range(r.randint(1, 6))]
        for z, c in collector.build_theme(spec(palette=pal))["zones"].items():
            L, C, _ = _lch(c["crystal"])
            assert 0.65 <= L <= 0.80 and C >= 0.10, f"cristal de {z} sin cuerpo: {L:.2f}/{C:.3f} con {pal}"
            assert c["crystal"] != c["accent"] and _lch(c["accent"])[0] > L + 0.03, "el acento (texto) tiene que ser claramente más claro que el cristal"


def test_los_arboles_del_prado_y_las_cumbres_son_verdes_con_cualquier_paleta():
    r = random.Random(37)
    fuera = 0
    for _ in range(80):
        pal = ["#%06x" % r.randrange(1 << 24) for _ in range(r.randint(1, 6))]
        zonas = collector.build_theme(spec(palette=pal))["zones"]
        for z in ("meadow", "peaks"):
            h = _lch(zonas[z]["foliage"])[2]
            assert 100.0 <= h <= 175.0, f"el follaje de {z} no es verde ({h:.0f}°) con {pal}"
        fuera += not (100.0 <= _lch(zonas["isles"]["foliage"])[2] <= 175.0)
    assert fuera > 0, "control: las islas del cielo sí pueden tener árboles de otro color (si todas dieran verde, el rango de arriba no distinguiría nada)"


def test_paletas_vacias_o_extremas_dan_un_tema_completo():
    for pal in ([], ["#000000"], ["#ffffff"], ["#ff0000", "#00ff00", "#0000ff"], [{"hex": "#808080", "weight": 5}]):
        t = collector.build_theme(spec(palette=pal))
        assert set(t) == {"ui", "zones", "hub", "lighting"} and set(t["zones"]) == set(collector.ZONE_IDS)
        for c in t["ui"].values():
            assert len(c) == 3 and all(0 <= v <= 255 for v in c)


# ───────────────────────────────────────────────────────────── exportador
def test_exportar_escribe_un_proyecto_completo_con_huellas(tmp_path):
    out = tmp_path / "juego"
    rep = rojo.export_collector(spec(), out, format=False)
    assert rep["title"] == "Jardín de Luz" and rep["format"] == {"ran": False}
    meta = json.loads((out / "kernel-game.json").read_text(encoding="utf-8"))
    assert meta["archetype"] == "collector" and meta["spec"]["name"] == "Jardín de Luz"
    for rel in ("default.project.json", "README.md", "src/shared/Content.luau", "src/server/Main.server.luau", "src/client/Hud.client.luau", "tests/run.luau", "selene.toml", "stylua.toml"):
        assert (out / rel).is_file(), rel
    for rel, sha in meta["files"].items():
        assert rojo._sha(out / rel) == sha, f"la huella de {rel} no coincide"
    proj = json.loads((out / "default.project.json").read_text(encoding="utf-8"))
    assert proj["name"] == "Jardín de Luz" and proj["tree"]["ReplicatedStorage"]["Shared"]["$path"] == "src/shared"
    # no se llevan cachés ni binarios de compilación de la plantilla
    assert not list(out.rglob("__pycache__")) and not list(out.rglob("*.rbxl"))


def test_exportar_dos_veces_es_identico_y_no_borra_archivos_ajenos(tmp_path):
    out = tmp_path / "juego"
    out.mkdir()
    (out / "mis_notas.txt").write_text("no tocar", encoding="utf-8")
    rojo.export_collector(spec(), out, format=False)
    a = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    rojo.export_collector(spec(), out, format=False)
    b = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert a == b and b["mis_notas.txt"] == b"no tocar"


def test_la_plantilla_no_incluye_archivos_temporales_de_desarrollo():
    nombres = {p.name for p in rojo.TEMPLATE.rglob("*") if p.is_file()}
    assert not {n for n in nombres if n.startswith("_")}, "archivos temporales en la plantilla: " + ", ".join(sorted(n for n in nombres if n.startswith("_")))
    assert not any(n.endswith((".rbxl", ".rbxlx", ".pyc")) for n in nombres)


# ───────────────────────────────────────────────────────────── verificación con las herramientas reales (Rojo, Lune, StyLua, Selene)
HERRAMIENTAS = {n: rojo.find_tool(n) for n in ("rojo", "lune", "stylua", "selene")}
faltan = [n for n, p in HERRAMIENTAS.items() if not p]


@pytest.mark.slow
@pytest.mark.skipif(bool(faltan), reason=f"faltan herramientas de Roblox en este equipo: {faltan} (engine/bootstrap.sh --all o engine ensure --wait las instalan)")
def test_proyecto_exportado_pasa_rojo_lune_stylua_y_selene(tmp_path):
    out = tmp_path / "juego"
    rep = rojo.export_collector(spec(), out)
    assert rep["format"]["ok"], rep["format"]
    for fmt in ("rbxl", "rbxlx"):
        r = subprocess.run([HERRAMIENTAS["rojo"], "build", "-o", f"juego.{fmt}"], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        assert r.returncode == 0, r.stderr
        assert (out / f"juego.{fmt}").stat().st_size > 20_000
    r = subprocess.run([HERRAMIENTAS["lune"], "run", "tests/run"], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    resumen = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
    assert r.returncode == 0 and resumen and "failed=0" in resumen[-1], r.stdout[-2500:] + r.stderr[-800:]
    r = subprocess.run([HERRAMIENTAS["stylua"], "--check", "."], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    r = subprocess.run([HERRAMIENTAS["selene"], "."], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]


@pytest.mark.slow
@pytest.mark.skipif(bool(faltan), reason=f"faltan herramientas de Roblox en este equipo: {faltan}")
def test_dos_juegos_distintos_pasan_el_mismo_conjunto_de_pruebas(tmp_path):
    """El generador no está pegado a una sola semilla/paleta/idioma: un juego en inglés con otra paleta también tiene que pasar todo."""
    out = tmp_path / "game_en"
    rojo.export_collector(spec(name="Skyward Glow", lang="en", seed=99, palette=["#2255cc", "#f2f2f2", "#101820", "#d93f6a"]), out)
    r = subprocess.run([HERRAMIENTAS["lune"], "run", "tests/run"], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    resumen = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
    assert r.returncode == 0 and resumen and "failed=0" in resumen[-1], r.stdout[-2500:] + r.stderr[-800:]
