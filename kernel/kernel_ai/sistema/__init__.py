"""«Sistema»: buscar juegos y entender sus mecánicas, leer prompts o código pegados (como TEXTO: nunca se ejecutan) y armar con eso un diseño
de sistema que alimenta un juego. Lo que Kernel sabe implementar se prueba con el robot al crear el juego; lo demás queda anotado como pendiente."""
from __future__ import annotations

import re
import time

from ..core import jsonio, paths
from ..core.errors import UserError

MAX_TEXTO = 2_000_000

# conceptos de un sistema de juego: id -> (nombre es, nombre en, expresión en prosa o en código)
CONCEPTOS = {
    "salto": ("Salto", "Jump", r"\bjump|\bsalt(?:o|a|ar)\b|is_on_floor|IsGrounded"),
    "movimiento": ("Movimiento", "Movement", r"move_and_slide|CharacterController|\bwalk|\bcamin|\bvelocity\b|\bvelocidad\b|\bMoveTowards\b"),
    "vida": ("Vida y daño", "Health and damage", r"\bhealth\b|\bhp\b|take_?damage|\bvida(?:s)?\b|\bda[ñn]o\b|\bhearts?\b|corazones"),
    "inventario": ("Inventario", "Inventory", r"inventor(?:y|ies)|inventari|\bslots?\b|mochila|backpack|add_item|AddItem"),
    "guardado": ("Guardado", "Saving", r"save_?game|load_?game|PlayerPrefs|DataStore|\bguardar\b|\bpartida guardada|checkpoint"),
    "dialogo": ("Diálogos", "Dialogue", r"dialog(?:ue|o)|conversaci|\bNPC\b"),
    "enemigos": ("Enemigos con IA", "Enemy AI", r"\benem(?:y|ies|igos?)\b|NavMesh|NavigationAgent|PathfindingService|\bpatrol|patrull"),
    "disparo": ("Disparo", "Shooting", r"\bshoot|\bbullet|projectile|dispar|raycast"),
    "combate": ("Combate cuerpo a cuerpo", "Melee combat", r"\bmelee\b|\bsword\b|espada|\bcombo\b|hitbox|atac(?:ar|a)\b|attack"),
    "fisica": ("Física de objetos", "Object physics", r"RigidBody|Rigidbody|AddForce|apply_(?:central_)?impulse|\bf[ií]sica\b|ragdoll"),
    "camara": ("Cámara", "Camera", r"Camera3D|CurrentCamera|Cinemachine|SpringArm|c[aá]mara|camera"),
    "economia": ("Economía y tienda", "Economy and shop", r"\bcoins?\b|\bmoney\b|moneda|tienda|\bshop\b|precio|\bprice\b"),
    "misiones": ("Misiones", "Quests", r"\bquests?\b|misi[oó]n|\bobjective"),
    "construccion": ("Construcción", "Building", r"craft|constru(?:ir|cci)|\bbuild mode\b"),
    "multijugador": ("Multijugador", "Multiplayer", r"multiplayer|multijugador|RemoteEvent|MultiplayerPeer|\bserver\b|\bonline\b"),
    "clima": ("Clima y ciclo de día", "Weather and day cycle", r"weather|clima|lluvia|day.?night|d[ií]a y noche"),
}
# lo que en código merece aviso antes de que alguien lo copie a otro lado (Kernel no lo ejecuta)
RIESGOS = {"ejecuta programas": r"OS\.execute|os\.system|subprocess|Process\.Start|ShellExecute|io\.popen|os\.execute",
           "evalúa texto como código": r"\beval\s*\(|\bexec\s*\(|loadstring|Expression\.new",
           "usa la red": r"HTTPRequest|HttpService|requests\.|urllib|WebClient|UnityWebRequest|https?://",
           "borra archivos": r"rm -rf|shutil\.rmtree|DirAccess\.remove|File\.Delete|os\.remove"}
LENGUAJES = (("GDScript", r"^\s*(?:extends \w+|func \w+\(|@export|signal \w+)"), ("C#", r"^\s*(?:using \w+;|public (?:class|void)|\[SerializeField\])"),
             ("Lua", r"^\s*(?:local \w+ =|function \w+[.:]?\w*\()|game:GetService"), ("Python", r"^\s*(?:def \w+\(|import \w+|from \w+ import)"),
             ("JavaScript", r"^\s*(?:const \w+ =|let \w+ =|function \w+\()"))
_AGREGAR = re.compile(r"\b(?:agreg\w+|a[ñn]ad\w+|sum[aá]\w*|quiero que (?:tenga|haya)|add)\s+([^.;!?\n]+)", re.I)


def _mecanicas():
    from ..juegos.tramos import MECANICAS
    return MECANICAS


def analizar(texto: str) -> dict:
    """Prosa, prompt o código -> qué mecánicas y conceptos nombra, qué pide recuperar y agregar, y qué avisos merece. Solo lee."""
    from ..proyecto import bloques
    texto = (texto or "").strip()
    if not texto:
        raise UserError("no hay nada para leer")
    if len(texto) > MAX_TEXTO:
        raise UserError("el texto pasa los 2.000.000 de caracteres")
    lenguaje = next((n for n, rx in LENGUAJES if re.search(rx, texto, re.M)), None)
    mecanicas = [k for k, v in _mecanicas().items() if re.search(v[2], texto, re.I)]
    conceptos = {k: sorted({m.group(0) for m in re.finditer(rx, texto, re.I)})[:6] for k, (_, _, rx) in CONCEPTOS.items() if re.search(rx, texto, re.I)}
    return {"tipo": "código" if lenguaje else "texto", "lenguaje": lenguaje, "caracteres": len(texto), "mecanicas": mecanicas, "conceptos": conceptos,
            "recuperar": [x["que"] for x in bloques.recuperar(texto)][:100], "agregar": [m.group(1).strip()[:300] for m in _AGREGAR.finditer(texto)][:100],
            "avisos": [n for n, rx in RIESGOS.items() if re.search(rx, texto)], "ejecutado": False}


def buscar(juego: str, *, lang: str = "es", cliente=None) -> dict:
    """La entrada pública de un juego (Wikipedia) -> sus mecánicas estimadas. No se guarda el texto, solo las etiquetas y la evidencia."""
    from ..research import mechanics
    from ..research.http import FetchError, Polite
    from ..research.wiki import mediawiki_extract
    juego = (juego or "").strip()[:120]
    if not juego:
        raise UserError("escribí el nombre del juego")
    cliente = cliente or Polite()
    for idioma in dict.fromkeys((lang if lang in ("es", "en") else "es", "en")):
        api = f"https://{idioma}.wikipedia.org/w/api.php"
        try:
            texto = mediawiki_extract(cliente, api, juego, 6000)
        except (FetchError, ValueError, OSError) as e:
            raise UserError(f"no pude buscar (¿sin conexión?): {e}") from e
        if texto:
            a = analizar(texto)
            return {"juego": juego, "fuente": f"https://{idioma}.wikipedia.org/wiki/{juego.replace(' ', '_')}", "mecanicas": a["mecanicas"],
                    "conceptos": a["conceptos"], "rasgos": mechanics.extract(juego, texto), "texto_guardado": False,
                    "nota": "estimación a partir de la introducción de la enciclopedia: corregila si no es así"}
    raise UserError(f"no encontré «{juego}» en la enciclopedia: probá con el título exacto")


# ------------------------------------------------------------------------------------------------ diseños
def _carpeta():
    return paths.sub("sistema")


def disenar(nombre: str, entradas: list, *, agregar: str = "", recuperar: str = "") -> dict:
    """Junta lo hallado y lo pegado en un diseño: qué se implementa ya (se prueba al crear el juego) y qué queda pendiente."""
    extra = analizar(f"{agregar}\n{recuperar}") if (agregar + recuperar).strip() else {"mecanicas": [], "conceptos": {}}
    mecanicas, conceptos = list(extra["mecanicas"]), set(extra["conceptos"])
    for e in entradas:
        mecanicas += e.get("mecanicas", [])
        conceptos |= set(e.get("conceptos", {}))
    mecanicas = [m for m in dict.fromkeys(mecanicas) if m in _mecanicas()]
    ya = {"salto", "movimiento", "vida", "camara", "guardado"}                  # lo que todo juego de Kernel ya trae
    if not mecanicas and not conceptos and not (agregar + recuperar).strip():
        raise UserError("no hay mecánicas para armar: buscá un juego o pegá una descripción")
    d = {"id": time.strftime("%Y%m%d-%H%M%S"), "nombre": (nombre or "Sistema").strip()[:80], "mecanicas": mecanicas,
         "incluidos": sorted(conceptos & ya), "pendientes": sorted(conceptos - ya), "recuperar": recuperar.strip()[:20000], "agregar": agregar.strip()[:20000],
         "fuentes": [e.get("fuente") or e.get("lenguaje") or e.get("tipo") for e in entradas], "version": 1}
    jsonio.write_json(_carpeta() / f"{d['id']}.json", d)
    return d


def listar() -> list:
    return [jsonio.read_json(p) for p in sorted(_carpeta().glob("*.json"), reverse=True)]


def leer(did: str) -> dict:
    if not re.fullmatch(r"\d{8}-\d{6}", did or ""):
        raise UserError("diseño inválido")
    p = _carpeta() / f"{did}.json"
    if not p.is_file():
        raise UserError("ese diseño no existe")
    return jsonio.read_json(p)


def aplicar(did: str, proyecto) -> dict:
    """Pasa el diseño a un juego como pedidos de mecánica: al crearlo, el robot juega y prueba cada una."""
    d = leer(did)
    nombres = [_mecanicas()[m][0] for m in d["mecanicas"]]
    lineas = [f"Mecánica: {n}." for n in nombres]
    lineas += [x for x in (d["agregar"], d["recuperar"]) if x]
    if not lineas:
        raise UserError("este diseño no tiene nada que Kernel ya sepa implementar")
    proyecto.decir("\n".join(lineas), "F")
    return {"aplicadas": nombres, "pendientes": d["pendientes"]}


__all__ = ["CONCEPTOS", "analizar", "aplicar", "buscar", "disenar", "leer", "listar"]
