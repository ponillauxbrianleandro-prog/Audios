"""El cuestionario del modo guiado (04 §4): doce secciones que se ven enteras desde el principio, con qué preparar para cada una.

Cada sección dice qué área de requisitos alimenta: así una respuesta larga, o un pedido completo, se reparte sola entre las secciones."""
from __future__ import annotations

SECCIONES = (
    {"id": "A", "areas": ("juego",), "referencias": False,
     "es": ("Identidad y visión", "De qué trata el juego y qué tiene que sentir quien juega.", "La idea en tus palabras.",
            ["¿Cómo se llama (aunque sea provisorio) y cuál es la idea central?", "¿Qué género es, y para quién?", "¿Qué querés que sienta, descubra o logre quien juega?", "¿Qué es innegociable?"]),
     "en": ("Identity and vision", "What the game is about and what the player should feel.", "The idea in your own words.",
            ["What is its (working) name and core idea?", "What genre is it, and for whom?", "What should the player feel, discover or achieve?", "What is non-negotiable?"])},
    {"id": "B", "areas": ("estilo",), "referencias": True,
     "es": ("Referencias y dirección creativa", "Qué tomar de otras obras y qué no copiar.", "Imágenes, capturas o nombres de obras, diciendo qué tomar de cada una.",
            ["¿Qué juegos, películas, libros o imágenes son referencia, y qué tomar de cada uno?", "¿Qué no hay que copiar?", "¿Son objetivos estrictos o inspiración?"]),
     "en": ("References and creative direction", "What to take from other works and what not to copy.", "Images, screenshots or titles, saying what to take from each.",
            ["Which works are references, and what to take from each?", "What must not be copied?", "Strict targets or loose inspiration?"])},
    {"id": "C", "areas": ("entorno",), "referencias": True,
     "es": ("Mundo, escenario y contexto", "Dónde y cuándo pasa.", "Fotos de lugares, mapas, época y datos que importen.",
            ["¿Dónde y en qué época pasa?", "¿Qué tiene que ser históricamente fiel y qué se puede inventar?", "¿Cómo son el clima y la arquitectura?"]),
     "en": ("World, setting and grounding", "Where and when it happens.", "Photos of places, maps, period and facts that matter.",
            ["Where and when does it take place?", "What must be historically accurate and what may be invented?", "What are the climate and architecture like?"])},
    {"id": "D", "areas": ("personaje",), "referencias": True,
     "es": ("Protagonista y personajes", "Quiénes son, cómo se ven y cómo actúan.", "Imágenes de frente, costado y espalda si las tenés; ropa y equipo.",
            ["¿Quién es el protagonista y qué quiere?", "¿Cómo se ve: silueta, ropa, equipo, colores?", "¿Qué otros personajes hay y cómo se comportan?"]),
     "en": ("Player and other characters", "Who they are, how they look and act.", "Front, side and back images if you have them; clothes and equipment.",
            ["Who is the protagonist and what do they want?", "How do they look: silhouette, clothes, gear, colours?", "Which other characters are there and how do they behave?"])},
    {"id": "E", "areas": ("estilo", "objeto"), "referencias": True,
     "es": ("Producción visual y recursos", "Estilo, materiales, luz y objetos del mundo.", "Referencias de estilo, de objetos y de materiales.",
            ["¿2D, 3D o mezcla? ¿Con qué estilo y paleta?", "¿Qué objetos importantes hay?", "¿Hacen falta variantes, daños o cambios de ropa?"]),
     "en": ("Visual production and assets", "Style, materials, light and world objects.", "Style, object and material references.",
            ["2D, 3D or hybrid? Which style and palette?", "Which important objects are there?", "Are variations, damage states or outfits needed?"])},
    {"id": "F", "areas": ("mecanica",), "referencias": False,
     "es": ("Jugabilidad y mecánicas", "Qué se puede hacer y con qué reglas.", "Ejemplos de juegos cuyas acciones te gusten.",
            ["¿Cuál es el ciclo de juego?", "¿Qué acciones tiene quien juega y qué no puede hacer?", "¿Cómo se gana y cómo se pierde?"]),
     "en": ("Gameplay and mechanics", "What can be done and under which rules.", "Games whose actions you like.",
            ["What is the core loop?", "Which actions does the player have, and what can't they do?", "How do you win and lose?"])},
    {"id": "G", "areas": ("juego", "mecanica"), "referencias": False,
     "es": ("Estructura y progresión", "Cómo está organizado y cómo avanza.", "Cuántos niveles o zonas imaginás.",
            ["¿Lineal, con centro, mundo abierto, por misiones?", "¿Cuántos niveles y cuánto dura?", "¿Qué se desbloquea, cómo se guarda y cómo termina?"]),
     "en": ("Structure and progression", "How it is organised and advances.", "How many levels or areas you picture.",
            ["Linear, hub, open world, missions?", "How many levels and how long?", "What unlocks, how is it saved, how does it end?"])},
    {"id": "H", "areas": ("entorno", "mecanica"), "referencias": True,
     "es": ("Diseño de niveles", "Qué pasa en cada nivel.", "Planos, bocetos o imágenes por nivel, o dejalo a cargo de Kernel.",
            ["¿Qué pasa en cada nivel y qué hay que lograr?", "¿Qué lugares, objetos y personajes importan?", "¿Seguís tus referencias o diseña Kernel?"]),
     "en": ("Level and scenario design", "What happens in each level.", "Maps, sketches or images per level, or leave it to Kernel.",
            ["What happens in each level and what is the goal?", "Which places, objects and characters matter?", "Follow your references or let Kernel design?"])},
    {"id": "I", "areas": ("juego",), "referencias": False,
     "es": ("Historia", "Trama, tono y cómo se cuenta.", "Lo que ya tengas escrito.",
            ["¿Cuál es la historia y el conflicto?", "¿Cómo hablan los personajes?", "¿Cuánta libertad tiene Kernel con el relato?"]),
     "en": ("Narrative", "Plot, tone and how it is told.", "Anything you have written.",
            ["What is the story and conflict?", "How do characters speak?", "How much narrative freedom does Kernel have?"])},
    {"id": "J", "areas": ("audio", "interfaz"), "referencias": False,
     "es": ("Sonido y presentación", "Música, sonidos, menús y cámara.", "Ejemplos de música o menús que te gusten.",
            ["¿Qué música y sonidos?", "¿Cómo son el menú y lo que se ve en pantalla?", "¿Cómo se mueve la cámara y hay escenas?"]),
     "en": ("Audio and presentation", "Music, sound, menus and camera.", "Music or menu examples you like.",
            ["Which music and sounds?", "What are the menu and HUD like?", "How does the camera move and are there cutscenes?"])},
    {"id": "K", "areas": ("plataforma",), "referencias": False,
     "es": ("Técnica y entrega", "Dónde se juega y con qué.", "Tu teléfono o computadora, si querés que corra ahí.",
            ["¿Para qué plataformas y con qué controles?", "¿Sin conexión o en línea? ¿Qué idiomas?", "¿Qué equipo hay para probar?"]),
     "en": ("Technical and delivery", "Where it is played and with what.", "Your phone or computer, if it should run there.",
            ["Which platforms and controls?", "Offline or online? Which languages?", "What hardware is there to test on?"])},
    {"id": "L", "areas": ("mecanica", "juego"), "referencias": False,
     "es": ("Detalle final de juego", "De principio a fin, qué hace quien juega.", "El recorrido como te lo imaginás.",
            ["¿Qué hace quien juega de principio a fin?", "¿Qué cambia si gana, pierde o explora?", "¿Qué tiene que tener para estar terminado?"]),
     "en": ("Final gameplay details", "What the player does from start to end.", "The run as you picture it.",
            ["What does the player do from start to end?", "What changes on success, failure or exploring?", "What must it have to count as complete?"])},
)
IDS = tuple(s["id"] for s in SECCIONES)
ESTADOS = ("sin_empezar", "en_curso", "respondida", "falta_aclarar", "lista", "salteada")


def seccion(sid: str) -> dict:
    for s in SECCIONES:
        if s["id"] == sid:
            return s
    raise ValueError(f"sección desconocida: {sid!r}")


def vista(sid: str, lang: str = "es") -> dict:
    s = seccion(sid)
    titulo, descripcion, preparar, preguntas = s["en" if lang == "en" else "es"]
    return {"id": sid, "titulo": titulo, "descripcion": descripcion, "preparar": preparar, "preguntas": preguntas, "referencias": s["referencias"]}


def seccion_de(area: str) -> str:
    """A qué sección va por defecto una idea de esta área."""
    return next((s["id"] for s in SECCIONES if s["areas"][0] == area), "A")
