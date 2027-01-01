"""Lo que Kernel sabe hacer, dónde anda, con qué lo mide y cuándo lo usa solo.

Es la «memoria de capacidades» de Kernel: cada entrada dice QUÉ hace, CÓMO (con qué método), DÓNDE anda (teléfono, PC), QUÉ MIDE y CUÁNDO la elige sola, y el
estado se calcula en cada máquina con sondas reales (¿está la red de análisis?, ¿hay ffmpeg?, ¿Godot?, ¿qué pasó la última vez que se consultó cada fuente de
búsqueda?), nunca con promesas. Lo que todavía está aprendiendo también está escrito, con su próxima mejora.

La usan tres cosas: (1) el planificador (`recommend` arma el camino para lo que recibió: imágenes, pedido, video…), (2) cada corrida (`Ledger` anota lo que de
verdad se usó y compara con lo planeado: lo que no se pudo queda dicho en el informe) y (3) la pantalla «Qué sabe hacer Kernel» y la herramienta MCP."""
from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass

READY, LIMITED, UNAVAILABLE, UNTESTED, NOT_YET = "ready", "limited", "unavailable", "untested", "not_yet"
STATE_LABEL = {READY: "anda", LIMITED: "en mejora", UNAVAILABLE: "no disponible acá", UNTESTED: "sin probar", NOT_YET: "aprendiendo"}
AREAS = {"ver": "Ver y entender una imagen", "estilo": "Aprender un estilo", "dibujar": "Dibujar desde cero", "mover": "Mover y animar", "inventar": "Cambiar e inventar",
         "buscar": "Buscar y estudiar referencias", "juegos": "Juegos", "agente": "Decidir y controlarse", "app": "La aplicación"}
AREA_ORDER = tuple(AREAS)


@dataclass(frozen=True)
class Capability:
    id: str
    area: str
    title: str
    does: str                  # qué hace, en una frase
    how: str                   # con qué método
    where: str                 # dónde anda
    measures: str              # qué mide / qué evidencia deja
    when: str                  # cuándo la elige sola
    needs: tuple = ()          # sondas que tienen que dar sí
    optional: tuple = ()       # sondas que la mejoran (sin ellas anda, pero queda «en mejora»)
    next: str = ""             # qué mide hoy lo que falta y cuál es la próxima mejora (nunca un techo: se mide y se sigue mejorando)
    not_yet: bool = False      # todavía lo está aprendiendo (se lista igual, para no prometer de más)


# ------------------------------------------------------------------------------------------ sondas
def _has_module(name: str) -> tuple[bool, str]:
    try:
        return importlib.util.find_spec(name) is not None, name
    except (ImportError, ValueError):
        return False, name


def _probe_net(name: str):
    def f(ctx):
        from ..nn import onnxlite
        ok = onnxlite.available(name)
        return ok, "viene en el paquete" if ok else "no está en esta instalación"
    return f


def _probe_which(cmd: str):
    def f(ctx):
        p = shutil.which(cmd)
        return bool(p), cmd if p else f"no hay «{cmd}» en esta máquina"
    return f


def _probe_godot(ctx):
    from ..game import godot
    p = godot.find()
    return bool(p), "Godot instalado" if p else "no hay Godot en esta máquina (el proyecto se escribe igual)"


def _probe_blender(ctx):
    from ..pro3d import blender
    p = blender.find()
    return bool(p), "Blender instalado" if p else "no hay Blender (el dibujo sale igual con el maniquí propio)"


def _probe_roblox(ctx):
    from ..game import rojo
    missing = [n for n in ("rojo", "lune", "stylua", "selene") if not rojo.find_tool(n)]
    return not missing, "Rojo, Lune, StyLua y selene" if not missing else "faltan: " + ", ".join(missing)


def _probe_torch(ctx):
    ok, _ = _has_module("torch")
    return ok, "PyTorch instalado" if ok else "sin PyTorch (en el teléfono no viene)"


def _probe_always(ctx):
    return True, ""


PROBES = {
    "core": _probe_always,
    "net:u2netp": _probe_net("u2netp"),
    "net:movenet": _probe_net("movenet_lightning"),
    "ffmpeg": _probe_which("ffmpeg"),
    "godot": _probe_godot,
    "blender": _probe_blender,
    "roblox": _probe_roblox,
    "torch": _probe_torch,
}


# ------------------------------------------------------------------------------------------ el registro
def _actions() -> str:
    from ..character import mannequin as M
    return ", ".join(M.poses.label(a) for a in M.poses.ACTIONS)


CAPS: tuple = (
    # — ver —
    Capability("see.person", "ver", "Encontrar al personaje", "Separa al personaje de logos, números, íconos, menús y fondo; si hay una persona, es el personaje.",
               "Red de «lo que destaca» + piezas pegadas al cuerpo + descarte de lo que flota aparte; lo descartado queda a la vista y se corrige con un toque.",
               "teléfono y PC", "Máscara del personaje y % de área descartada (logos/íconos/fondo); aparece en «Cómo vi tu imagen».", "Siempre que recibe una imagen.",
               needs=("core",), optional=("net:u2netp",), next="Sin la red de análisis separa con reglas de color y cercanía y se equivoca más en fondos complicados; con la red, la separación mejora (se mide con la confianza de la máscara)."),
    Capability("see.pose", "ver", "Leer la pose y el esqueleto", "Mide dónde están cabeza, hombros, codos, muñecas, caderas, rodillas y pies; lo que no se ve se marca «inferido».",
               "Red de puntos del cuerpo (MoveNet) o, sin ella, el esqueleto de un ajuste de proporciones; varias pasadas (escalas y espejo) con control de proporciones.",
               "teléfono y PC", "Ángulo medio de diferencia de la pose nueva contra la de tu imagen (por segmento).", "Siempre que hay una figura.",
               needs=("core",), optional=("net:movenet",), next="Si faltan las piernas en la imagen no se mide lo que no se ve: se completan por reglas y se marcan «inferido» hasta encontrar otra vista que las muestre."),
    Capability("see.card", "ver", "Armar la ficha de diseño", "Anota, parte por parte, qué ve: pelo, sombrero, cara, ropa de arriba y de abajo, calzado, manos, objeto en la mano, colores y proporciones.",
               "Medición de color y forma por zona del cuerpo; reglas de vestuario para lo tapado (con pantalón hay calzado, etc.).",
               "teléfono y PC", "La ficha (≤ 8 KB, sin píxeles) con la procedencia de cada dato: medido, inferido o por defecto.", "Después de ver al personaje.", needs=("core",),
               next="La ficha deja una marca del color donde hay una insignia o una textura fina; el modelo de réplica (0.4) las traza con su forma exacta."),
    # — estilo —
    Capability("style.learn", "estilo", "Aprender el estilo", "Mide paleta, ADN de pincelada, forma de las manchas, luz y, si es pixel art, el tamaño del píxel y los tonos por color.",
               "Cápsula de estilo (se exporta como texto `*.kernel-style.txt` y se comparte).", "teléfono y PC", "Número de colores, píxel nativo, bandas de luz y contorno medidos de tus imágenes.",
               "Siempre; con una galería, de todas las imágenes.", needs=("core",)),
    Capability("style.gallery", "estilo", "Estudiar una galería", "De varias imágenes: saca las repetidas, estudia cada personaje, aprende UN estilo y rehace cada personaje desde cero antes de crear lo pedido.",
               "Huella perceptual para repetidas + el mismo camino de una imagen aplicado a cada una.", "teléfono y PC", "Cantidad de imágenes, repetidas descartadas, un dibujo rehecho por personaje.",
               "Cuando recibe más de una imagen (compartir varias, elegir varias, «Tomar imágenes de esta página»).", needs=("core",)),
    # — dibujar —
    Capability("draw.mannequin", "dibujar", "Dibujar desde la ficha (sin copiar)", "Construye el personaje en 3D con piezas propias y lo dibuja; el generador recibe la ficha y la pose, NUNCA la imagen.",
               "Maniquí articulado con piezas de ropa y accesorios, trazado de esferas ortográfico, sombreado propio.", "teléfono y PC",
               "Prueba de construcción: dibujo idéntico byte a byte aunque se cambie o borre tu imagen; un generador tramposo tiene que fallar (control negativo).",
               "Siempre: es lo único que dibuja la «Obra nueva».", needs=("core",), next="Es un maniquí estilizado y queda como apoyo: la identidad pasa a la réplica (silueta exacta → partes → volumen → detalle → entrenar hasta igualar)."),
    Capability("draw.pixel", "dibujar", "Pixel art", "Cuadrícula, rampas de tonos por color, contorno y líneas internas; los miembros de atrás van un tono más oscuros para que se lean.",
               "Reducción del dibujo 3D a la cuadrícula medida de tu estilo.", "teléfono y PC", "Colores usados, píxel nativo, pinceladas de píxel que suman exactamente el dibujo final.",
               "Cuando el estilo medido es pixel art.", needs=("core",)),
    Capability("draw.painted", "dibujar", "Pintado por etapas", "Pinta como una persona: gesto, volúmenes, color base, luz y sombra, detalles; guarda cada pincelada y se puede ver el procedimiento.",
               "Pinceles propios (trazos con ADN de pincelada) sobre el dibujo del maniquí; para antes de tiempo si una pasada ya no mejora.", "teléfono y PC",
               "Pinceladas por etapa, tiempo por etapa y por qué paró.", "Cuando el estilo medido no es pixel art.", needs=("core",),
               next="Rostros y texturas finas se pintan en más pasadas hasta igualar la referencia; se mide la energía de textura contra el original y se sigue mejorando."),
    Capability("draw.blender", "dibujar", "Render realista con Blender", "Si hay Blender en la PC, un render 3D más rico del mismo personaje.", "Blender sin pantalla (opcional).", "solo PC",
               "Imagen y registro del render.", "Solo si lo pedís y la herramienta está.", needs=("blender",)),
    # — mover —
    Capability("move.clips", "mover", "Animar con huesos reales", "Caminar, correr, saltar, agacharse, apuntar, disparar (retroceso y fogonazo), saludar, festejar, bailar, golpear, vuelta completa…",
               "Esqueleto 3D con largo de huesos constante, pies que se apoyan en el suelo, anticipación y seguimiento; cada acción con su propia velocidad.", "teléfono y PC",
               "Variación del largo de huesos (%), deslizamiento del pie de apoyo (% de la altura), piezas sueltas por cuadro, alcance de las manos al arma.",
               "Sin pedido: la acción del arma que lleva (o caminar) + una segunda + vuelta completa; con pedido, la que nombres.", needs=("core",)),
    Capability("move.secondary", "mover", "Movimiento secundario", "Pelo que se balancea con resortes, parpadeo, expresiones y fogonazo del arma.", "Resorte amortiguado impulsado por la aceleración del cuerpo.", "teléfono y PC",
               "Ángulo máximo del pelo, cierre del bucle, cuadros con fogonazo.", "En todas las animaciones.", needs=("core",)),
    Capability("move.from_video", "mover", "Movimiento desde un video tuyo", "De un video que compartas: pose en cada cuadro (solo números, no píxeles) → un clip propio.",
               "Lectura de pose por cuadro y paso a los huesos del maniquí.", "teléfono y PC", "Cuadros leídos, poses halladas y confianza.",
               "Cuando compartís un video.", needs=("core",), not_yet=True,
               next="Estoy aprendiendo a pasar el movimiento de un video a una animación propia (pose por cuadro → huesos). Mientras tanto estudio el video o animación compartidos en «Estudiar un video o animación»."),
    # — inventar —
    Capability("invent.same", "inventar", "El mismo personaje, otra pose", "Sin pedido: mismo personaje, otra pose, animado y con variantes; la cara y el cuerpo no cambian.", "Cambia la pose, no la ficha.", "teléfono y PC",
               "Lista de lo que cambió: vacía para la cara y el cuerpo.", "Cuando no pedís nada.", needs=("core",)),
    Capability("invent.variants", "inventar", "Variantes", "Otros colores, paleta cálida, colores opuestos, otra ropa, otro sombrero.", "Cambios de ficha con paleta armónica.", "teléfono y PC",
               "Qué se cambió en cada variante.", "Con y sin pedido.", needs=("core",)),
    Capability("invent.words", "inventar", "Cambios con palabras", "«Pelo rojo, sin sombrero, con escopeta»: la ficha cambia, la persona no.", "Lectura del pedido por palabras en castellano e inglés.", "teléfono y PC",
               "Lo que entendió y lo que no entendió.", "Cuando el pedido nombra rasgos.", needs=("core",)),
    Capability("invent.new", "inventar", "Otro personaje del mismo estilo", "Diseña un personaje nuevo (silueta, paleta y atributos distintos) con las proporciones y el trazo del estilo.",
               "Generador de fichas con guardas de novedad.", "teléfono y PC", "Prendas distintas, distancia de color, cara distinta, y si pasó o no la guarda.", "Cuando pedís «otro personaje».", needs=("core",)),
    Capability("replica.make", "dibujar", "Réplica de una imagen", "Rehace una imagen de cero: polígonos sobre la cuadrícula en pixel art, pinceladas con ancho, color y textura en una pintada; después la repite sin ver tu imagen para probarlo.",
               "Silueta primero (boceto geométrico → contorno medido con los colores de la imagen), después partes, volumen y detalle; entrena contra la referencia y verifica con la imagen borrada y con basura.",
               "teléfono y PC", "Comparación original | réplica | diferencia, etapas, capas (personaje y escenario aparte), SSIM, ΔE, textura, y el sello «repetida sin ver la imagen».", "Cuando tocás «Hacer la réplica» en un personaje.",
               needs=("core",),
               next="Bajar la parte de la imagen que se pinta con pinceladas de menos de 3 px (hoy el 75 % de lo visible en la imagen realista) y sumar otras poses y ángulos de la réplica."),
    Capability("replica.extra", "dibujar", "Poses, personaje nuevo y 3D de una réplica", "A partir de la réplica: otras poses y un ciclo de animación deformando sus trazos, el mismo cuerpo con equipo y silueta nuevos (pintado con el estilo medido de tu imagen) y el personaje en 3D por capas (cuerpo, ropa, pincel).",
               "Rig por partes con la pose cero idéntica a la réplica; vestuario nuevo con silueta primero y guardas de novedad (control negativo: el mismo personaje solo recoloreado tiene que fallar); 3D con cáscaras de ropa que el cuerpo no atraviesa y choques medidos.",
               "PC (en el teléfono, solo pixel art; Blender solo en PC)", "Hoja de poses, comparación original | nuevo, vistas y poses en 3D, GLB, y las medidas con las malas.", "Cuando tocás Poses, Personaje nuevo o 3D en una imagen.",
               needs=("core",),
               next="Vestuario para cuerpos que no son el de la vaquera, tela con plegado real y pincelado repintado sobre las texturas."),
    # — buscar —
    Capability("research.investigate", "buscar", "Investigar en cada corrida", "Abre toda corrida buscando referencias abiertas del personaje y del estilo (otras vistas, hojas de modelo, paleta, materiales) y muestra qué encontró.",
               "Consultas armadas con lo medido (y, si lo permitís, el nombre del personaje) contra Wikimedia Commons, Openverse y museos; cada fuente con su estado; si una falla se prueba otra; análisis en memoria.",
               "teléfono y PC", "Consultas, fuentes (con su estado), hallazgos con licencia, autoría y qué aportó cada uno; «sin red» si no hubo.", "Siempre, al abrir cada corrida.", needs=("core",),
               next="Sumar fuentes con tu clave (Europeana, Smithsonian, Flickr, Pexels, Unsplash, Sketchfab) y poner a los hallazgos de vistas a completar el modelo del personaje."),
    Capability("research.analyze", "buscar", "Analizar una imagen encontrada", "Mira una referencia abierta EN MEMORIA y guarda solo rasgos y procedencia (autor, licencia, enlace); ningún píxel.",
               "Análisis de paleta, luz y estilo.", "teléfono y PC", "Rasgos medidos y procedencia.", "Después de encontrar una referencia.", needs=("core",)),
    Capability("research.video", "buscar", "Estudiar un video o animación que compartís", "Saca cuadros repartidos de un video o de un GIF/WebP animado que vos compartiste, descarta los repetidos y los estudia como una galería.",
               "Lectura local del archivo: GIF/WebP/PNG animados con Pillow; MP4, MOV, WebM, MKV y AVI con ffmpeg. No baja videos de ningún sitio ni se hace pasar por otro aparato.",
               "teléfono (GIF/WebP) y PC (todo)", "Cuadros leídos, repetidos y vacíos descartados.", "Cuando compartís un video o una animación.", needs=("core",), optional=("ffmpeg",),
               next="Sin ffmpeg (el teléfono no lo trae) leo GIF y WebP animados; MP4/MOV/WebM andan en la PC y se está sumando su lectura en el teléfono."),
    # — juegos —
    Capability("game.godot", "juegos", "Proyecto Godot", "Escribe un proyecto Godot 2D/3D y, si Godot está, lo verifica y exporta.", "Plantillas propias con bot de autoprueba.", "PC (teléfono: solo escribe)",
               "Proyecto verificado con el motor; si no hay motor lo dice.", "Cuando elegís Godot.", needs=("core",), optional=("godot",)),
    Capability("game.roblox", "juegos", "Juego de Roblox", "Escribe el proyecto para Rojo y, si están las herramientas, lo construye y prueba.", "Plantilla Luau propia con pruebas en Lune.", "PC (teléfono: solo escribe)",
               "Construcción y pruebas del proyecto.", "Cuando elegís Roblox.", needs=("core",), optional=("roblox",)),
    # — agente —
    Capability("agent.plan", "agente", "Decidir qué hacer", "De lo que recibe (imágenes, pedido, video) arma el camino y lo explica en castellano.", "Planificador con reglas + este registro.", "teléfono y PC",
               "«Qué decidí hacer y por qué» en cada corrida.", "Siempre.", needs=("core",)),
    Capability("agent.critic", "agente", "Controlarse", "Mide largo de huesos, piezas sueltas, costuras, alcance de las manos al arma, zonas prohibidas (logos) y paleta; no rellena minutos.", "Auditorías con controles negativos.", "teléfono y PC",
               "Informe de la corrida con las métricas, también las malas.", "Después de cada dibujo y cada animación.", needs=("core",)),
    # — app —
    Capability("app.report", "app", "Enviar informe", "Arma un zip con registros, la ficha de la corrida y miniaturas para mandártelo a vos o a quien ayude; sin tus imágenes.", "Zip por la hoja de compartir (Android) o descarga (PC).",
               "teléfono y PC", "Lista de lo que lleva.", "Cuando algo sale mal.", needs=("core",)),
    Capability("app.update", "app", "Buscar actualización", "Abre la página de descargas en el navegador y muestra la huella SHA-256 del instalador para comprobarlo.", "Sin instalar nada por su cuenta (no pide permiso de instalar).",
               "teléfono y PC", "Versión instalada contra la publicada.", "Cuando lo pedís.", needs=("core",)),
)

SOURCES = ("cleveland", "artic", "openverse", "wikimedia", "met", "polyhaven", "ambientcg")
SOURCE_TITLE = {"cleveland": "Museo de Cleveland (dominio público)", "artic": "Instituto de Arte de Chicago (dominio público)", "openverse": "Openverse (licencias abiertas)",
                "wikimedia": "Wikimedia Commons (licencias abiertas)",
                "met": "Metropolitan Museum (dominio público)", "polyhaven": "Poly Haven (materiales CC0)", "ambientcg": "ambientCG (materiales CC0)"}
SOURCE_WHAT = {"cleveland": "obras de museo: retratos, vestimenta, figuras", "artic": "obras de museo: retratos, vestimenta, figuras",
               "openverse": "fotos e ilustraciones con licencia abierta", "wikimedia": "fotos y dibujos con licencia abierta (poses, ropa, personajes)",
               "met": "obras y vestimenta de museo", "polyhaven": "texturas y materiales", "ambientcg": "texturas y materiales"}


def _source_caps() -> list:
    return [Capability(f"research.{s}", "buscar", f"Buscar en {SOURCE_TITLE[s]}", f"Busca {SOURCE_WHAT[s]} con autor, licencia y enlace guardados.",
                       "API documentada, identificación honesta, pocos pedidos por minuto; respeta lo que cada sitio pide (robots.txt).", "teléfono y PC",
                       "Resultados reales de la última consulta y el motivo si falló.", "Cuando necesita referencias de poses, ropa o personajes.", needs=("core",)) for s in SOURCES]


def all_caps() -> list:
    return list(CAPS) + _source_caps()


BY_ID = {c.id: c for c in all_caps()}


# ------------------------------------------------------------------------------------------ estado en esta máquina
def probe_all(ctx=None) -> dict:
    out = {}
    for name, f in PROBES.items():
        try:
            ok, detail = f(ctx)
        except Exception as e:   # noqa: BLE001 — una sonda que falla es «no está»: nunca puede tirar abajo la pantalla
            ok, detail = False, f"no se pudo comprobar ({type(e).__name__})"
        out[name] = {"ok": bool(ok), "detail": detail}
    return out


def status(home=None, ctx=None) -> dict:
    """-> {"areas": {...}, "capabilities": [...con estado...], "probes": {...}, "sources": {...}}. `home`: carpeta de datos (para la salud de las fuentes de búsqueda)."""
    probes = probe_all(ctx)
    health = {}
    if home is not None:
        from ..research import health as H
        health = H.summary(home, SOURCES)
    rows = []
    for c in all_caps():
        missing = [n for n in c.needs if not probes.get(n, {}).get("ok")]
        lacking = [n for n in c.optional if not probes.get(n, {}).get("ok")]
        why = ""
        if c.not_yet:
            state, why = NOT_YET, c.next
        elif missing:
            state, why = UNAVAILABLE, "; ".join(probes[n]["detail"] for n in missing)
        elif c.id.startswith("research.") and c.id.split(".", 1)[1] in SOURCES:
            h = health.get(c.id.split(".", 1)[1], {"state": "never"})
            hs = h.get("state")
            state = READY if hs == "ok" else (UNTESTED if hs == "never" else UNAVAILABLE)
            why = "" if hs == "ok" else ("Nunca se consultó en este aparato: tocá «Probar el buscador»." if hs == "never" else h.get("label", "") + (f": {h['detail']}" if h.get("detail") else ""))
            if hs == "ok" and h.get("at"):
                why = f"última consulta con resultados: {h['at']}"
        elif lacking:
            state, why = LIMITED, "; ".join(probes[n]["detail"] for n in lacking) + (f". {c.next}" if c.next else "")
        else:
            state, why = READY, ""
        nxt = c.next
        if c.id == "move.clips":
            nxt = "Acciones: " + _actions()
        rows.append({"id": c.id, "area": c.area, "title": c.title, "does": c.does, "how": c.how, "where": c.where, "measures": c.measures, "when": c.when,
                     "state": state, "state_label": STATE_LABEL[state], "why": why, "next": nxt})
    return {"areas": [{"id": a, "title": AREAS[a]} for a in AREA_ORDER], "capabilities": rows, "probes": probes, "sources": health,
            "summary": {s: sum(1 for r in rows if r["state"] == s) for s in (READY, LIMITED, UNAVAILABLE, UNTESTED, NOT_YET)}}


# ------------------------------------------------------------------------------------------ qué hacer con lo que llega
def recommend(*, n_images: int = 1, has_person: bool = True, text: str = "", kind: str = "pixel", wants_new: bool = False, has_video: bool = False,
              wants_search: bool = False) -> list:
    """Camino que Kernel elige SOLO para lo que recibió. -> lista ordenada de ids de capacidades (cada una existe en `BY_ID`)."""
    path = []
    if n_images >= 1:
        path += ["see.person", "see.pose", "see.card"]
    if n_images > 1:
        path += ["style.gallery"]
    path += ["style.learn", "agent.plan", "research.investigate"]
    if has_video:
        path += ["move.from_video"]
    if wants_search:
        path += [f"research.{s}" for s in SOURCES[:2]] + ["research.analyze"]
    path += ["draw.mannequin", "draw.pixel" if kind == "pixel" else "draw.painted", "move.clips", "move.secondary"]
    path += ["invent.new"] if wants_new else (["invent.words"] if text.strip() else ["invent.same"])
    path += ["invent.variants", "agent.critic"]
    seen = []
    for p in path:
        if p in BY_ID and p not in seen:
            seen.append(p)
    return seen


class Ledger:
    """Anota lo que una corrida USÓ de verdad (cada paso lo marca cuando termina) y compara con lo que había planeado."""

    def __init__(self, planned=()):
        self.planned = list(planned)
        self.used: dict = {}
        self.failed: dict = {}

    def use(self, cap_id: str, note: str = "") -> None:
        if cap_id not in BY_ID:
            raise KeyError(f"capacidad desconocida: {cap_id}")
        self.used[cap_id] = note

    def fail(self, cap_id: str, why: str) -> None:
        if cap_id not in BY_ID:
            raise KeyError(f"capacidad desconocida: {cap_id}")
        self.failed[cap_id] = why

    def report(self) -> dict:
        missing = [c for c in self.planned if c not in self.used]
        extra = [c for c in self.used if c not in self.planned]
        return {"planned": self.planned,
                "used": [{"id": k, "title": BY_ID[k].title, "note": v} for k, v in self.used.items()],
                "not_used": [{"id": k, "title": BY_ID[k].title, "why": self.failed.get(k, "no hizo falta en esta corrida")} for k in missing],
                "extra": extra}
