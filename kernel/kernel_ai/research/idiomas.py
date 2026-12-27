"""Idiomas del buscador: la frase de la persona se busca PRIMERO en su idioma, tal cual; los demás idiomas son pasadas aparte y marcadas.

Sin traductor: solo se traducen los términos que están en `GLOSARIO` (arte, ropa, objetos). Lo que no está NO se inventa: queda en `sin_traducir` y se informa.
La detección es por reglas (palabras frecuentes, signos y alfabeto); ante la duda se usa el idioma configurado en la app y se dice que fue por eso."""
from __future__ import annotations

import re
import unicodedata

IDIOMAS = ("es", "en", "pt", "fr", "de", "it", "sr")
NOMBRE = {"es": "español", "en": "inglés", "pt": "portugués", "fr": "francés", "de": "alemán", "it": "italiano", "sr": "serbio"}
OTROS_POR_DEFECTO = {"es": ("en", "pt"), "en": ("es", "fr"), "pt": ("es", "en"), "fr": ("en", "es"), "de": ("en", "fr"), "it": ("en", "es"), "sr": ("en", "de")}

_COMUNES = {
    "es": "el la los las un una unos unas del al con sin para por que como de en y o pero muy más mi su sus este esta quiero hacé hace hacer crear dibujá personaje abrigo ropa imagen mundo pelo",
    "en": "the a an of with without for and or but very my his her their this that i want make create draw character coat clothes image world hair",
    "pt": "o os as um uma uns do da dos das com sem para por que como em e ou mas muito meu minha este esta quero fazer criar desenhar personagem casaco roupa imagem mundo cabelo não",
    "fr": "le les un une des du avec sans pour que comme et ou mais très mon son ses ce cette je veux faire créer dessiner personnage manteau vêtements image monde cheveux",
    "de": "der die das ein eine mit ohne für und oder aber sehr mein sein ihr dieser diese ich will machen erstellen zeichnen figur mantel kleidung bild welt haare",
    "it": "il lo gli un una del della con senza per che come e o ma molto mio suo questo questa voglio fare creare disegnare personaggio cappotto vestiti immagine mondo capelli",
    "sr": "i ili ali sa bez za da kao na u je su moj ovaj ova hocu napraviti nacrtati lik kaput odeca slika svet kosa",
}
_PALABRAS = {k: frozenset(v.split()) for k, v in _COMUNES.items()}
_SIGNOS = {"es": "ñ¿¡", "pt": "ãõ", "de": "ßäöü", "sr": "đ", "fr": "œëî"}

# un concepto por fila: cada idioma con su término (y variantes separadas por «|»)
GLOSARIO = [
    {"es": "vaquera|vaquero", "en": "cowgirl|cowboy", "pt": "vaqueira|vaqueiro", "fr": "cow-boy", "de": "cowboy|cowgirl", "it": "cowboy", "sr": "kauboj"},
    {"es": "sombrero vaquero", "en": "cowboy hat", "pt": "chapéu de vaqueiro", "fr": "chapeau de cow-boy", "de": "cowboyhut", "it": "cappello da cowboy", "sr": "kaubojski šešir"},
    {"es": "gorra", "en": "cap", "pt": "boné", "fr": "casquette", "de": "mütze", "it": "berretto", "sr": "kačket"},
    {"es": "capucha", "en": "hood", "pt": "capuz", "fr": "capuche", "de": "kapuze", "it": "cappuccio", "sr": "kapuljača"},
    {"es": "máscara", "en": "mask", "pt": "máscara", "fr": "masque", "de": "maske", "it": "maschera", "sr": "maska"},
    {"es": "pistola", "en": "pistol", "pt": "pistola", "fr": "pistolet", "de": "pistole", "it": "pistola", "sr": "pištolj"},
    {"es": "insignia", "en": "badge", "pt": "distintivo", "fr": "insigne", "de": "abzeichen", "it": "distintivo", "sr": "značka"},
    {"es": "bolsa de cinturón", "en": "pouch", "pt": "bolsa de cinto", "fr": "sacoche", "de": "gürteltasche", "it": "marsupio", "sr": "torbica"},
    {"es": "funda", "en": "holster", "pt": "coldre", "fr": "étui", "de": "holster", "it": "fondina", "sr": "futrola"},
    {"es": "soldado", "en": "soldier", "pt": "soldado", "fr": "soldat", "de": "soldat", "it": "soldato", "sr": "vojnik"},
    {"es": "personaje", "en": "character", "pt": "personagem", "fr": "personnage", "de": "figur", "it": "personaggio", "sr": "lik"},
    {"es": "abrigo", "en": "coat", "pt": "casaco", "fr": "manteau", "de": "mantel", "it": "cappotto", "sr": "kaput"},
    {"es": "vestido", "en": "dress", "pt": "vestido", "fr": "robe", "de": "kleid", "it": "abito", "sr": "haljina"},
    {"es": "sombrero", "en": "hat", "pt": "chapéu", "fr": "chapeau", "de": "hut", "it": "cappello", "sr": "šešir"},
    {"es": "casco", "en": "helmet", "pt": "capacete", "fr": "casque", "de": "helm", "it": "casco|elmo", "sr": "šlem"},
    {"es": "máscara de gas", "en": "gas mask", "pt": "máscara de gás", "fr": "masque à gaz", "de": "gasmaske", "it": "maschera antigas", "sr": "gas maska"},
    {"es": "boina", "en": "beret", "pt": "boina", "fr": "béret", "de": "baskenmütze", "it": "basco", "sr": "beretka"},
    {"es": "botas", "en": "boots", "pt": "botas", "fr": "bottes", "de": "stiefel", "it": "stivali", "sr": "čizme"},
    {"es": "chaleco", "en": "vest", "pt": "colete", "fr": "gilet", "de": "weste", "it": "gilet", "sr": "prsluk"},
    {"es": "cinturón", "en": "belt", "pt": "cinto", "fr": "ceinture", "de": "gürtel", "it": "cintura", "sr": "kaiš"},
    {"es": "armadura", "en": "armor", "pt": "armadura", "fr": "armure", "de": "rüstung", "it": "armatura", "sr": "oklop"},
    {"es": "revólver", "en": "revolver", "pt": "revólver", "fr": "revolver", "de": "revolver", "it": "rivoltella", "sr": "revolver"},
    {"es": "rifle|fusil", "en": "rifle", "pt": "rifle|fuzil", "fr": "fusil", "de": "gewehr", "it": "fucile", "sr": "puška"},
    {"es": "azulejos", "en": "tiles", "pt": "azulejos", "fr": "carrelage", "de": "fliesen", "it": "piastrelle", "sr": "pločice"},
    {"es": "lavabo", "en": "washbasin|sink", "pt": "lavatório", "fr": "lavabo", "de": "waschbecken", "it": "lavandino", "sr": "lavabo"},
    {"es": "espejo", "en": "mirror", "pt": "espelho", "fr": "miroir", "de": "spiegel", "it": "specchio", "sr": "ogledalo"},
    {"es": "piel", "en": "skin", "pt": "pele", "fr": "peau", "de": "haut", "it": "pelle", "sr": "koža"},
    {"es": "tela", "en": "fabric", "pt": "tecido", "fr": "tissu", "de": "stoff", "it": "tessuto", "sr": "tkanina"},
    {"es": "hoja de personaje", "en": "character sheet|model sheet", "pt": "folha de personagem", "fr": "fiche de personnage", "de": "charakterblatt", "it": "scheda del personaggio", "sr": "list lika"},
    {"es": "hoja de sprites", "en": "sprite sheet", "pt": "folha de sprites", "fr": "planche de sprites", "de": "sprite-blatt", "it": "foglio sprite", "sr": "sprajt list"},
    {"es": "pixel art", "en": "pixel art", "pt": "pixel art", "fr": "pixel art", "de": "pixelkunst", "it": "pixel art", "sr": "piksel art"},
    {"es": "personaje pintado", "en": "painted character", "pt": "personagem pintado", "fr": "personnage peint", "de": "gemalte figur", "it": "personaggio dipinto", "sr": "naslikani lik"},
]


def plano(s: str) -> str:
    """Minúsculas y sin acentos (para comparar; nunca para mostrar ni para consultar)."""
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if not unicodedata.combining(c))


def detectar(texto: str, por_defecto: str = "es") -> dict:
    """-> {lang, como}. `como`: «alfabeto», «palabras», «signos» o «configuración» (no había con qué decidir)."""
    t = (texto or "").lower()
    if re.search("[\u0400-\u04ff]", t):
        return {"lang": "sr", "como": "alfabeto"}
    palabras = re.findall(r"[^\W\d_]+", t, flags=re.UNICODE)
    puntos = {k: sum(1.0 for w in palabras if w in v) for k, v in _PALABRAS.items()}
    signos = {k: sum(t.count(c) for c in v) for k, v in _SIGNOS.items()}
    for k, n in signos.items():
        puntos[k] += 2.0 * n
    orden = sorted(puntos.items(), key=lambda kv: (-kv[1], kv[0] != por_defecto))
    mejor, valor = orden[0]
    if valor <= 0 or (len(orden) > 1 and orden[1][1] == valor and mejor != por_defecto):
        return {"lang": por_defecto, "como": "configuración"}
    return {"lang": mejor, "como": "signos" if signos.get(mejor) else "palabras"}


def _formas(fila: dict, lang: str) -> list[str]:
    return [f for f in fila.get(lang, "").split("|") if f]


def traducir(frase: str, de: str, a: str) -> dict:
    """Traduce SOLO los conceptos del glosario. -> {q, terminos: [(de, a)], sin_traducir: [palabras]}. `q` queda vacío si no reconoció ningún concepto."""
    resto = f" {plano(frase)} "
    hallados = []
    pares = sorted(((plano(f), _formas(fila, a)[0], fila) for fila in GLOSARIO for f in _formas(fila, de) if _formas(fila, a)), key=lambda p: -len(p[0]))
    for origen, destino, _ in pares:
        m = re.search(rf"(?<!\w){re.escape(origen)}(?:s|es)?(?!\w)", resto)
        if m:
            hallados.append((m.start(), origen, destino))
            resto = resto[:m.start()] + " " * (m.end() - m.start()) + resto[m.end():]
    hallados.sort()
    ignorar = {plano(w) for w in _PALABRAS.get(de, ())} - {plano(f) for fila in GLOSARIO for f in _formas(fila, de)}
    sobran = [w for w in re.findall(r"[^\W\d_]+", resto, flags=re.UNICODE) if w not in ignorar and len(w) > 2]
    q = " ".join(dict.fromkeys(d for _, _, d in hallados))
    return {"q": q, "terminos": [(o, d) for _, o, d in hallados], "sin_traducir": sobran}


def termino(en: str, lang: str) -> str:
    """El término del glosario que en inglés es `en`, en `lang` (si no está, `en` tal cual)."""
    for fila in GLOSARIO:
        if en.lower() in _formas(fila, "en"):
            f = _formas(fila, lang)
            return f[0] if f else en
    return en
