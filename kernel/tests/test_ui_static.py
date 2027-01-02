"""Interfaz web: comprobaciones estáticas (sin navegador). Cada una tiene un control negativo que la haría fallar:
  · textos: el español y el inglés tienen las MISMAS claves y los mismos {marcadores}; toda clave que usa el código existe; no sobran claves;
  · seguridad: nada de innerHTML/eval/estilos en línea (la CSP los bloquearía y además son el camino de la inyección);
  · accesibilidad: contraste WCAG AA de los colores de diseño en claro y en oscuro;
  · archivos que el servidor tiene que servir (manifiesto, service worker, íconos) y que el HTML referencia."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "kernel_ai" / "ui"
JS = sorted(p for p in (UI / "js").rglob("*.js") if "lang" not in p.parts)
ENTRY = re.compile(r'^\s*("(?:[^"\\]|\\.)*")\s*:\s*("(?:[^"\\]|\\.)*")\s*,?\s*(?://.*)?$')


def load_lang(code: str) -> dict:
    out = {}
    for n, line in enumerate((UI / "js" / "lang" / f"{code}.js").read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("export") or s == "};":
            continue
        m = ENTRY.match(line)
        assert m, f"{code}.js:{n}: línea que no es «clave»: «texto» → {line!r}"
        k = json.loads(m.group(1))
        assert k not in out, f"{code}.js:{n}: clave repetida {k}"
        out[k] = json.loads(m.group(2))
    return out


ES, EN = load_lang("es"), load_lang("en")


def holes(s: str) -> set:
    return set(re.findall(r"\{(\w+)\}", s))


def test_los_dos_idiomas_tienen_las_mismas_claves_y_marcadores():
    assert set(ES) == set(EN), f"solo en es: {sorted(set(ES) - set(EN))[:8]} · solo en en: {sorted(set(EN) - set(ES))[:8]}"
    for k in ES:
        assert holes(ES[k]) == holes(EN[k]), f"{k}: los marcadores difieren ({holes(ES[k])} vs {holes(EN[k])})"
        assert ES[k].strip() and EN[k].strip(), f"{k}: texto vacío"
    # un texto en inglés que es idéntico al español suele ser una traducción olvidada (salvo nombres propios y siglas)
    same_ok = {"common.error", "fam.social", "mode.pixel", "research.pixel_art", "set.general", "lex.slime", "academia.style_natural", "sys.game_ph"}      # palabras que se escriben igual en los dos idiomas
    same = sorted(k for k in ES if ES[k] == EN[k] and re.search(r"[a-záéíóú]{4,}", ES[k]) and not k.startswith(("plat.", "research.src_")) and k not in same_ok)
    assert not same, f"sin traducir: {same}"


def used_keys():
    """(claves literales usadas, prefijos dinámicos usados) por el código de la interfaz y por index.html."""
    literal, dynamic = set(), set()
    for f in JS:
        s = f.read_text(encoding="utf-8")
        for m in re.finditer(r'''["']([a-z][a-z0-9_]*\.[a-z0-9_.]*[a-z0-9_])["']''', s):
            k = m.group(1)
            if k.startswith("kernel.ui") or k.endswith((".js", ".css", ".png", ".json", ".webp", ".gif")):
                continue
            literal.add(k)
        for m in re.finditer(r'''t\(\s*["']([a-z][a-z0-9_.]*)["']\s*\+''', s):
            dynamic.add(m.group(1))
    html = (UI / "index.html").read_text(encoding="utf-8")
    literal |= set(re.findall(r'data-i18n(?:-aria)?="([^"]+)"', html))
    literal.add("skip")
    return literal, dynamic


def lex_ids(lexicon) -> set:
    ids = set()
    for tab in (lexicon.CREATURES, lexicon.BLOBS, lexicon.PROPS, lexicon.HAIR, lexicon.OUTFIT, lexicon.HELD, lexicon.HAT, lexicon.BUILD, lexicon.POSE, lexicon.BIOMES, lexicon.TIMES, lexicon.COLORABLE):
        ids |= set(tab.values())
    for params in lexicon.HUMANOID_WORDS.values():
        ids |= {v for v in params.values() if isinstance(v, str)}
    return ids


def expected_dynamic() -> dict:
    """Todos los valores que pueden llegar a cada prefijo dinámico, leídos del código Python que los produce (así, si se agrega uno allá, esta prueba obliga a traducirlo acá)."""
    from kernel_ai.dibujo.hoja import ACABADOS
    from kernel_ai.lengua import modelo
    from kernel_ai.proyecto import cuestionario, memoria
    from kernel_ai.artistic.capsule import MODES
    from kernel_ai.character import gltf
    from kernel_ai.style import descriptores
    from kernel_ai.core import perfiles
    from kernel_ai.academia import animar
    from kernel_ai.character.library import KINDS, TYPES, VIEWS
    from kernel_ai.game import design, godot_project
    from kernel_ai.semantic import lexicon, parser
    from kernel_ai.server import characters, platforms

    ops_src = (Path(__file__).resolve().parents[1] / "kernel_ai" / "server" / "ops.py").read_text(encoding="utf-8")
    api_src = (UI / "js" / "api.js").read_text(encoding="utf-8")
    app_src = (UI / "js" / "app.js").read_text(encoding="utf-8")
    hw_src = (Path(__file__).resolve().parents[1] / "kernel_ai" / "evaluation" / "hardware.py").read_text(encoding="utf-8")
    terminal = set(re.search(r'TERMINAL = new Set\(\[([^\]]*)\]\)', api_src).group(1).replace('"', "").replace(" ", "").split(","))
    platform_q = next(q for q in platforms.QUESTIONS if q["id"] == "platform")
    return {
        "mode.": set(MODES),
        "plat.": {o["value"] for o in platform_q["options"]},
        "step.": set(re.findall(r'"step": "(\w+)"', ops_src)),
        "fam.": set(design.FAMILY_NAMES),
        "rstatus.": set(design.STATUS_NAMES),
        "tier.": set(re.findall(r'"(\w+)": \{"max_side"', hw_src)),
        "job.": terminal | {"queued", "running"},
        "nav.": set(re.findall(r'^\s{2}(\w+): \{ icon:', app_src, re.M)),
        "parse.ref_": {r for r, _ in parser.REF_PAT},
        # «Juego»: áreas, estados de proyecto, de sección y de tarea salen de las listas del motor
        "game.area_": set(modelo.AREAS),
        "game.state_": set(memoria.ESTADOS_PROYECTO),
        "game.sec_": set(cuestionario.ESTADOS),
        "game.task_": set(memoria.ESTADOS_TAREA),
        "game.finish_": {"auto", *ACABADOS},
        "role.": set(lexicon.ROLE_WORDS.values()) | {"main"},
        "kind.": {"humanoid", "creature", "blob", "prop"},
        "exporter.": set(platforms.EXPORTERS),
        "plan.st.": {v["status"] for v in platforms.EXPORTERS.values()} | {"unverified", "prepared", "implemented"},
        "produce.dim_": set(godot_project.DIMENSIONS),          # 2d / 3d / hybrid: cada dimensión del juego de Godot tiene su palabra en los dos idiomas
        # lo que el parser muestra en la vista previa: cada valor de las tablas del léxico (y cada rol de color) tiene que tener palabra en los dos idiomas
        "lex.": lex_ids(lexicon) | {"body", "main"},
        "attr.": {"species", "kind", "hair", "outfit", "held", "hat", "build", "pose", "cape"},
        # «Mis personajes»: tipos, vistas, calidades y animaciones salen de las listas del motor
        "char.kind.": set(KINDS),
        "char.type.": set(TYPES),
        "char.view.": set(VIEWS),
        "char.q.": set(characters.QUALITIES),
        "char.q_hint.": set(characters.QUALITIES),
        "char.qo_hint.": set(characters.QUALITIES),
        "char.mode.": set(characters.MODES),
        "char.mode_hint.": set(characters.MODES),
        "char.tab_": {"points", "mask"},
        "char.brush_": {"add", "remove"},
        "action.": set(gltf.ACTIONS),
        "proc.": {"steps", "strokes"},
        "desc.": set(descriptores.ESCALA),
        "char.research_": {"ok", "error"},
        "scenes.profile_": {"pc", "celular", "compatibilidad", "data"},
        "scenes.kind_": set(perfiles.TIPOS),
        "academia.style_": set(animar.ESTILOS),
        "academia.div_": {"estilo", "personaje", "estilo_help", "personaje_help"},
        "academia.res_": {"1_reconstruccion", "hoja", "2_poses_y_luz", "3_animacion"},
        "academia.move_": set(animar.MOVIMIENTOS),
        "academia.garment_": {"abajo", "calzado"},
        "academia.state_": {"aprobado", "en_curso", "atascado", "rechazado", "trampa"},          # los estados que escribe la escalera
    }


def test_toda_clave_que_usa_el_codigo_existe_y_no_sobran():
    literal, dynamic = used_keys()
    exp = expected_dynamic()
    dyn_prefixes = {p if p.endswith((".", "_")) else p + "." for p in dynamic}
    assert dyn_prefixes <= set(exp), f"prefijos dinámicos sin lista esperada en esta prueba: {sorted(dyn_prefixes - set(exp))}"
    missing = sorted(k for k in literal if k not in ES and k + "_1" not in ES and not any(k.startswith(p) and k[len(p):] == "" for p in exp))
    # una cadena con forma de clave que no es clave (p. ej. un nombre de archivo o «document.body») se ve acá y se resuelve a mano
    assert not missing, f"el código usa claves que no existen en es.js: {missing}"
    needed = set(literal)
    for prefix in dyn_prefixes:
        for v in exp[prefix]:
            key = prefix + v
            assert key in ES, f"falta traducir «{key}» (el código Python puede producirlo)"
            needed.add(key)
    # claves que se usan sin que aparezcan como literal: valores de mapas (KIND, STATUS, SKIP…) cubiertos por las listas esperadas
    needed |= {k for k in ES for p in exp if k.startswith(p)}
    unused = sorted(k for k in ES if k not in needed and not (k.endswith("_1") and k[:-2] in needed))
    assert not unused, f"claves que ningún código usa (borrarlas o usarlas): {unused}"


def test_el_buscador_de_claves_puede_fallar():
    """Control negativo: si se le saca una clave a un idioma o se inventa un uso, las comprobaciones de arriba lo detectan."""
    es2 = dict(ES)
    es2.pop("common.save")
    assert set(es2) != set(EN)
    literal, _ = used_keys()
    assert "common.save" in literal, "el buscador ve las claves literales"
    assert holes("hola {n} y {name}") == {"n", "name"}


FORBIDDEN = [
    (r"\.innerHTML\b|\.outerHTML\b|insertAdjacentHTML|document\.write\(", "HTML armado con texto"),
    (r"\beval\(|new Function\(|setTimeout\(\s*[\"'`]|setInterval\(\s*[\"'`]", "código armado con texto"),
    (r"""style:\s*["'`]|setAttribute\(\s*["']style["']|\.cssText|style\s*=\s*["'`]""", "estilo en línea (la CSP lo bloquea)"),
    (r"\bonclick\s*=|\bonerror\s*=|javascript:", "manejador en línea"),
    (r"localStorage\.setItem\([^)]*(token|clave|password)", "guardar claves en el navegador"),
]


@pytest.mark.parametrize("pattern,why", FORBIDDEN, ids=[w for _, w in FORBIDDEN])
def test_el_codigo_de_la_interfaz_no_usa_construcciones_peligrosas(pattern, why):
    hits = []
    for f in JS + [UI / "index.html", UI / "sw.js"]:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("//"):
                continue
            if re.search(pattern, line):
                hits.append(f"{f.relative_to(UI)}:{n}: {line.strip()[:100]}")
    assert not hits, f"{why}:\n" + "\n".join(hits)


def test_el_detector_de_construcciones_peligrosas_puede_fallar():
    assert re.search(FORBIDDEN[0][0], "el.innerHTML = x") and re.search(FORBIDDEN[2][0], 'h("div", { style: "color:red" })')
    assert not re.search(FORBIDDEN[2][0], 'Object.assign(el.style, v); el.style.background = c;'), "asignar por CSSOM sí está permitido"


def test_index_no_trae_scripts_ni_estilos_en_linea_y_referencia_archivos_que_existen():
    html = (UI / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", html), "scripts en línea: la CSP los bloquea"
    assert "<style" not in html and not re.search(r"\sstyle=", html)
    for ref in re.findall(r'(?:href|src)="(/[^"#]*)"', html):
        f = UI / ref.removeprefix("/ui/").lstrip("/") if ref.startswith("/ui/") else UI / ref.lstrip("/")
        assert f.is_file(), f"index.html referencia {ref}, que no existe"
    assert 'rel="manifest"' in html and 'name="viewport"' in html and 'lang="es"' in html


def test_manifiesto_e_iconos():
    m = json.loads((UI / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["display"] == "standalone" and m["start_url"].startswith("/") and m["scope"] == "/"
    sizes = set()
    for ic in m["icons"]:
        f = UI / ic["src"].removeprefix("/ui/")
        assert f.is_file(), ic
        if ic["type"] == "image/png":
            from PIL import Image
            w, h = Image.open(f).size
            assert f"{w}x{h}" == ic["sizes"], (ic, w, h)
            sizes.add((w, ic["purpose"]))
    assert (192, "any") in sizes and (512, "any") in sizes and (512, "maskable") in sizes
    sw = (UI / "sw.js").read_text(encoding="utf-8")
    assert '"/api/"' in sw and "startsWith(\"/api/\")" in sw, "el service worker nunca toca /api"


# ───────────────────────────────────────────────────────────── contraste (WCAG 2.2 AA)
def tokens():
    css = (UI / "css" / "app.css").read_text(encoding="utf-8")

    def block(sel):
        m = re.search(sel + r"\s*\{([^}]*)\}", css, re.S)
        assert m, sel
        return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1)))
    light = block(r":root")
    return light, block(r':root\[data-theme="dark"\]'), block(r':root\[data-theme="auto"\]')


def luminance(hex_):
    r, g, b = (int(hex_.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


TEXT_PAIRS = [("ink", "bg"), ("ink", "surface"), ("ink", "surface-2"), ("muted", "bg"), ("muted", "surface"), ("muted", "surface-2"), ("accent", "bg"), ("accent", "surface"),
              ("accent", "surface-2"), ("accent", "accent-soft"), ("accent-ink", "accent"), ("ok", "ok-soft"), ("warn", "warn-soft"), ("danger", "danger-soft"), ("info", "info-soft"),
              ("ok", "surface"), ("danger", "surface"), ("danger", "bg"), ("bg", "ink"), ("bg", "ok"), ("bg", "danger")]


@pytest.mark.parametrize("theme", ["claro", "oscuro", "automático oscuro"])
def test_contraste_de_texto_wcag_aa(theme):
    light, dark, auto = tokens()
    t = {"claro": light, "oscuro": {**light, **dark}, "automático oscuro": {**light, **auto}}[theme]
    bad = [(a, b, round(ratio(t["--" + a], t["--" + b]), 2)) for a, b in TEXT_PAIRS if ratio(t["--" + a], t["--" + b]) < 4.5]
    assert not bad, f"contraste menor a 4,5:1 en el tema {theme}: {bad}"
    assert ratio(t["--focus"], t["--bg"]) >= 3 and ratio(t["--focus"], t["--surface"]) >= 3, "el anillo de foco necesita 3:1 contra el fondo"


def test_el_tema_automatico_oscuro_es_igual_al_oscuro():
    _, dark, auto = tokens()
    assert dark and dark == auto, "el tema automático (cuando el sistema es oscuro) tiene que valer lo mismo que el oscuro"


def test_el_contraste_se_puede_reprobar():
    assert ratio("#777777", "#888888") < 4.5 and ratio("#000000", "#ffffff") == pytest.approx(21.0)


@pytest.mark.skipif(shutil.which("node") is None, reason="hace falta Node.js")
def test_todo_el_javascript_de_la_interfaz_se_puede_leer():
    """Como MÓDULO: `node --check archivo.js` deja pasar errores en módulos (un paréntesis de menos en una vista llegó así hasta el navegador)."""
    raiz = Path(__file__).resolve().parents[1] / "kernel_ai" / "ui"
    malos = []
    for f in sorted(raiz.rglob("*.js")):
        r = subprocess.run(["node", "--input-type=module", "--check"], input=f.read_text(encoding="utf-8"), capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            malos.append(f"{f.name}: {r.stderr.strip().splitlines()[-3:]}")
    assert not malos, malos
