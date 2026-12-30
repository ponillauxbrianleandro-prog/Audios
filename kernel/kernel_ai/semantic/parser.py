"""Parser de pedidos en español/inglés → especificaciones de activos (AssetSpec) y entorno (EnvSpec). Reglas + léxico, determinista.
Lo que el motor no aplica pasa por el diccionario: queda en `entendidas` (se sabe qué es) o en `unparsed` (no se conoce). Nada se descarta. Las referencias «imagen N» se resuelven contra el almacén de referencias."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field

from ..lengua import entender as E
from . import lexicon as L
from .fuzzy import closest


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s.lower())


def _strip_acc(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


@dataclass
class AssetSpec:
    kind: str = "humanoid"                      # humanoid | creature | blob | prop
    name: str = ""
    role: str = "main"                           # main | secondary | enemy | npc | ally | boss | pet
    params: dict = field(default_factory=dict)  # parámetros de los constructores (hair, outfit, held, species, kind…)
    colors: dict = field(default_factory=dict)  # rol de paleta -> #hex (hair, skin, outfit, cape, hat, boots…)
    refs: dict = field(default_factory=dict)    # {"style": seq, "palette": seq, "shape": seq}
    count: int = 1
    text: str = ""
    notes: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


@dataclass
class EnvSpec:
    biome: str = ""
    time: str = "day"
    mood: list = field(default_factory=list)
    props: list = field(default_factory=list)
    colors: dict = field(default_factory=dict)
    text: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class Request:
    assets: list = field(default_factory=list)
    env: EnvSpec | None = None
    style_ref: int | None = None
    platform: str | None = None
    unparsed: list = field(default_factory=list)
    entendidas: list = field(default_factory=list)       # [{palabra, clase, glosa, fuente}]: se sabe qué es, todavía no se aplica
    equivalencias: list = field(default_factory=list)    # [(escrito, aplicado como)]: «pollera» → «skirt»
    unresolved_refs: list = field(default_factory=list)
    unused_refs: list = field(default_factory=list)      # «imagen N» nombradas sin decir qué tomar de ellas (estilo, colores o forma): se informa, no se ignora en silencio
    corrected: list = field(default_factory=list)        # [(escrito, entendido)]: errores de tipeo corregidos, se muestran

    def to_dict(self):
        return {"assets": [a.to_dict() for a in self.assets], "env": self.env.to_dict() if self.env else None, "style_ref": self.style_ref,
                "platform": self.platform, "unparsed": self.unparsed, "unresolved_refs": self.unresolved_refs, "unused_refs": self.unused_refs,
                "corrected": self.corrected, "entendidas": self.entendidas, "equivalencias": self.equivalencias}


NUM = r"(?:n[º°o]?\s*)?#?\s*(\d+)"
REF_PAT = [("style", rf"(?:estilo|style|manera|forma de pintar)\s+(?:de|of|from)\s+(?:la\s+|the\s+)?(?:imagen|image|img|foto|referencia)?\s*{NUM}"),
           ("palette", rf"(?:colores|paleta|colors|palette)\s+(?:de|of|from)\s+(?:la\s+|the\s+)?(?:imagen|image|img|foto|referencia)?\s*{NUM}"),
           ("shape", rf"(?:forma|silueta|dise[ñn]o|shape|silhouette|design|personaje|character)\s+(?:de|of|from)\s+(?:la\s+|the\s+)?(?:imagen|image|img|foto|referencia)?\s*{NUM}"),
           ("shape", rf"(?:como|igual\s+a|parecido\s+a|similar\s+a|basado\s+en|like|similar\s+to|based\s+on)\s+(?:la\s+|the\s+)?(?:imagen|image|img|foto|referencia|#)\s*{NUM}")]
STOP = set("sin without no ni ningun ninguna ningún un una unos unas el la los las de del al con y e o a en para por que su sus mi tu me te se lo le les es son esta este eso esa ese muy mas más como the a an of with and or in on for to is are it its my your that this these those please por favor haceme hacé hace hacer quiero want make create crear creá agregá agregar add dame give necesito need un poco algo par wear wears wearing holding has have llevar lleva vestir tenga tiene dos tres cuatro cinco seis siete ocho two three four five six seven eight".split())


KNOWN = ("imagen image img foto referencia estilo style plataforma platform juego game colores colors paleta palette forma silueta shape fondo "
         "background escena scene lugar ambiente setting cielo sky suelo ground parecido similar basado based igual como like pintar "
         "personaje personajes caballero quiero haceme necesito agregar crear sombrero").split()
NEGATE = re.compile(r"^(sin|without|no)$")


def _vocabulary() -> frozenset:
    global _VOCAB
    if _VOCAB is None:
        words = set(STOP) | set(KNOWN)
        for table in (L.COLORS, L.HAIR_COLOR_WORDS, L.HUMANOID_WORDS, L.CREATURES, L.BLOBS, L.PROPS, L.ROLE_WORDS, L.HAIR, L.OUTFIT,
                      L.HELD, L.HAT, L.BUILD, L.POSE, L.COLORABLE, L.BIOMES, L.TIMES, L.PLATFORMS):
            for key in table:
                words.update(key.split())
        words |= {_strip_acc(w) for w in words}
        _VOCAB = frozenset(words)
    return _VOCAB


_VOCAB = None


def fix_typos(text: str) -> tuple[str, list]:
    """Corrige palabras mal escritas contra el vocabulario propio («corriedno» → «corriendo»). -> (texto, [(escrito, entendido)])."""
    vocab = _vocabulary()
    fixed: list = []

    def swap(m):
        word = m.group(0)
        low = _norm(word)
        if low in vocab or _strip_acc(low) in vocab or any(s in vocab for s in _singular(_strip_acc(low))):
            return word
        if E.existe(low):                                   # es una palabra de verdad: no se cambia por otra parecida
            return word
        best = closest(_strip_acc(low), vocab)
        if not best:
            return word
        fixed.append((word, best))
        return best

    return re.sub(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", swap, text), fixed


def _negated(words: list) -> set:
    """Índices de las palabras que vienen después de «sin…» («sin casco», «sin ninguna capa»)."""
    out = set()
    for i, w in enumerate(words):
        if NEGATE.match(w):
            for j in range(i + 1, min(len(words), i + 3)):
                out.add(j)
                if words[j] not in ("ningun", "ningún", "ninguna", "ni", "el", "la", "un", "una", "a", "the", "any"):
                    break
    return out


def split_clauses(text: str) -> list:
    t = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"[.;\n]|,\s*(?=(?:y|and|un|una|a|an|con|with)\b)|\s+(?:y\s+además|and\s+also|además|also)\s+", t, flags=re.I)
    return [p.strip(" ,") for p in parts if p and p.strip(" ,")]


CONJ = re.compile(r"\s+(?:y|and)\s+(?=(?:(?:un|una|unos|unas|a|an|some)|\d+|dos|tres|cuatro|cinco|seis|siete|ocho|two|three|four|five|six|seven|eight)\s)", re.I)


def split_conjunction(clause: str) -> list:
    """«un caballero con capa roja y un zorro» -> dos cláusulas. «y/and» + artículo INDEFINIDO abre un sustantivo nuevo;
    «y espada» (sin artículo) o «y la espada» (definido) siguen siendo parte de la misma cláusula."""
    return [p.strip(" ,") for p in CONJ.split(clause) if p and p.strip(" ,")]


def _words(clause: str) -> list:
    return re.findall(r"[\wáéíóúüñÁÉÍÓÚÜÑ'-]+", _norm(clause))


def _singular(w: str):
    """Candidatos de singular de una palabra en plural (es/en): árboles→árbol, rocas→roca, foxes→fox, trees→tree."""
    out = []
    if len(w) > 3 and w.endswith("es"):
        out.append(w[:-2])
    if len(w) > 2 and w.endswith("s"):
        out.append(w[:-1])
    return out


def _lookup(table, w):
    v = table.get(w, table.get(_strip_acc(w)))
    if v is None:
        for sg in _singular(w):
            v = table.get(sg, table.get(_strip_acc(sg)))
            if v is not None:
                break
    return v


def _color(w: str):
    """#hex de una palabra de color (con género y plural: azul, azules, doradas); None si no es color."""
    v = L.COLORS.get(w) or L.COLORS.get(_strip_acc(w))
    if v is None:
        for sg in _singular(w):
            v = L.COLORS.get(sg) or L.COLORS.get(_strip_acc(sg))
            if v:
                break
    return v


def _find_color(words, i):
    """Color asociado a la palabra i: el vecino inmediato después (español: «capa azul») o antes (inglés: «red cape»);
    a distancia 2 solo si lo que está en medio es un conector («capa de azul», «cape of red»)."""
    def col(j):
        return _color(words[j]) if 0 <= j < len(words) else None
    for j in (i + 1, i - 1):
        if col(j):
            return col(j), j
    for j, mid in ((i + 2, i + 1), (i - 2, i - 1)):
        if col(j) and 0 <= mid < len(words) and words[mid] in ("de", "of", "color", "colored", "en", "in"):
            return col(j), j
    return None, None


def parse_asset(clause: str, resolve=None) -> tuple[AssetSpec | None, set, bool]:
    """Interpreta UNA cláusula como un activo. -> (spec o None, índices de palabras usadas, ¿nombra un sujeto?)
    Una cláusula sin sujeto («con capa roja y espada») es un modificador del activo anterior."""
    words = _words(clause)
    used = set()
    spec = AssetSpec(text=clause)
    subject = False
    # referencias «imagen N»
    low = _norm(clause)
    for kind, pat in REF_PAT:
        m = re.search(pat, low)
        if m:
            spec.refs.setdefault(kind, int(m.group(1)))
    # tipo
    for i, w in enumerate(words):
        if (sp := _lookup(L.CREATURES, w)):
            spec.kind, spec.params["species"] = "creature", sp
            spec.name = spec.name or sp
            used.add(i)
            subject = True
        elif (b := _lookup(L.BLOBS, w)):
            spec.kind, spec.params["kind"] = "blob", b
            spec.name = spec.name or b
            used.add(i)
            subject = True
    if spec.kind == "humanoid":
        for i, w in enumerate(words):
            if (h := _lookup(L.HUMANOID_WORDS, w)) is not None:
                spec.params.update(h)
                spec.name = spec.name or w
                used.add(i)
                subject = True
        found_h = any(_lookup(L.HUMANOID_WORDS, w) is not None for w in words)
        if not found_h:
            prop = next(((i, _lookup(L.PROPS, w)) for i, w in enumerate(words) if _lookup(L.PROPS, w)), None)
            # una espada o un arco SUELE ser accesorio del personaje: solo es «prop» si no hay otro sujeto en la cláusula
            if prop and not any(_lookup(L.CREATURES, w) or _lookup(L.BLOBS, w) for w in words):
                held_only = prop[1] == "sword" and found_h
                if not held_only:
                    spec.kind, spec.params["kind"], spec.name = "prop", prop[1], prop[1]
                    used.add(prop[0])
                    subject = True
    # rol
    for i, w in enumerate(words):
        if (r := _lookup(L.ROLE_WORDS, w)):
            spec.role = r
            used.add(i)
    # atributos
    table_for = [("hair", L.HAIR), ("outfit", L.OUTFIT), ("held", L.HELD), ("hat", L.HAT), ("build", L.BUILD), ("pose", L.POSE)]
    negated = _negated(words)
    if spec.kind == "humanoid":
        for i, w in enumerate(words):
            if i in negated:                                   # «sin casco», «sin espada»: se quita aunque el tipo lo traiga
                for key, tab in table_for:
                    if _lookup(tab, w):
                        spec.params.pop(key, None)
                        used.add(i)
                if w in ("pelo", "cabello", "hair"):
                    spec.params["hair"] = "bald"
                    used.add(i)
                if w in ("capa", "cape", "cloak"):
                    spec.params["cape"] = False
                    used.add(i)
                continue
            for key, tab in table_for:
                v = _lookup(tab, w)
                if v and not (key == "hair" and w in ("long", "short") and not any(x in words for x in ("hair", "pelo", "cabello", "haired"))):
                    if key in ("hair", "outfit", "held", "hat", "build", "pose"):
                        spec.params[key] = v
                        used.add(i)
        if any(w in ("capa", "cape", "cloak") and i not in negated for i, w in enumerate(words)):
            spec.params["cape"] = True
    elif spec.kind in ("creature", "blob"):
        for i, w in enumerate(words):
            if (v := _lookup(L.POSE, w)):
                spec.params["pose"] = v
                used.add(i)
    # colores: pelo por palabra (pelirrojo…), accesorios por adyacencia
    for i, w in enumerate(words):
        if w in L.HAIR_COLOR_WORDS:
            spec.colors["hair"] = L.HAIR_COLOR_WORDS[w]
            used.add(i)
        elif (role := _lookup(L.COLORABLE, w)):
            c, j = _find_color(words, i)
            if c:
                spec.colors[role] = c
                used.update({i, j})
    # color general no asignado («un zorro azul») -> pelaje/cuerpo
    for i, w in enumerate(words):
        c = _color(w)
        if c and i not in used:
            if spec.kind == "creature":
                spec.colors.setdefault("fur", c)
                used.add(i)
            elif spec.kind == "blob":
                spec.colors.setdefault("body", c)
                used.add(i)
            elif spec.kind == "humanoid" and "outfit" not in spec.colors:
                spec.colors["outfit"] = c
                used.add(i)
            elif spec.kind == "prop":
                spec.colors.setdefault("main", c)
                used.add(i)
    m = re.search(r"\b(\d+|dos|tres|cuatro|cinco|seis|siete|ocho|two|three|four|five|six|seven|eight)\s+(?:de\s+)?(\w+)(?:\s+(\w+))?", low)
    if m:
        # la cantidad cuenta al SUJETO (tres zorros, 5 monedas, dos enemigos slime), no a sus accesorios (un caballero con 3 espadas)
        tabs = {"creature": (L.CREATURES,), "blob": (L.BLOBS,), "prop": (L.PROPS,), "humanoid": (L.HUMANOID_WORDS,)}.get(spec.kind, ()) + (L.ROLE_WORDS,)
        if any(n and n.endswith("s") and any(_lookup(t, n) is not None for t in tabs) for n in (m.group(2), m.group(3))):
            n = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}.get(m.group(1)) or int(m.group(1))
            spec.count = max(1, min(12, n))
    if not used and not spec.refs:
        return None, used, subject
    return spec, used, subject


def parse_env(text: str) -> tuple[EnvSpec | None, set]:
    words = _words(text)
    env = EnvSpec(text=text)
    used = set()
    for i, w in enumerate(words):
        if (b := _lookup(L.BIOMES, w)):
            env.biome = env.biome or b
            used.add(i)
        if (t := _lookup(L.TIMES, w)):
            if t in ("dark", "storm"):
                env.mood.append(t)
            else:
                env.time = t
            used.add(i)
        if (p := _lookup(L.PROPS, w)) and p in ("tree", "pine", "bush", "rock", "house", "flower", "cloud"):
            env.props.append(p)
            used.add(i)
    for i, w in enumerate(words):
        c = _color(w) if w not in ("sky", "cielo") else None             # «sky» es también un color (celeste): acá nombra el cielo
        nxt = words[i + 1] if i + 1 < len(words) else ""
        prv = words[i - 1] if i > 0 else ""
        if c and (_lookup(L.BIOMES, prv) or _lookup(L.BIOMES, nxt) or nxt in ("cielo", "sky") or prv in ("cielo", "sky")):
            env.colors["sky" if ("cielo" in (nxt, prv) or "sky" in (nxt, prv)) else "ground"] = c        # «cielo rojo» / «red sky»
            used.add(i)
    has_context = bool(env.biome) or any(_lookup(L.TIMES, w) for w in words)
    if not has_context:                                       # «una roca» sola es un activo, no un entorno
        return None, set()
    return env, used


_APLICABLES = (L.HUMANOID_WORDS, L.CREATURES, L.BLOBS, L.PROPS, L.OUTFIT, L.HELD, L.HAT, L.COLORABLE, L.BIOMES)


def _equivalencias(text: str) -> tuple[str, list]:
    """Las palabras que el motor no conoce pero que nombran algo que sí sabe hacer se analizan con ese nombre; el pedido guardado no cambia."""
    vocab = _vocabulary()
    aplicable = {k for t in _APLICABLES for k in t}
    hechas: list = []

    def swap(m):
        w = m.group(0)
        low = _norm(w)
        if len(low) < 3 or low in vocab or _strip_acc(low) in vocab or any(s in vocab for s in _singular(_strip_acc(low))):
            return w
        eq = E.equivalente(low, aplicable, text)
        if eq is None:
            return w
        hechas.append((w, eq))
        return eq

    return re.sub(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", swap, text), hechas


def parse(text: str, resolve=None) -> Request:
    """Texto libre → Request. `resolve(seq)` (opcional) dice si una «imagen N» existe."""
    req = Request()
    original = text
    text, req.corrected = fix_typos(text)
    text, req.equivalencias = _equivalencias(text)
    low = _norm(text)
    for key, pat in L.PLATFORMS.items():
        if re.search(rf"\b{re.escape(key)}\b", low):
            req.platform = pat
            break
    m = re.search(rf"(?:en\s+el\s+)?(?:estilo|style)\s+(?:de|of|from)\s+(?:la\s+|the\s+)?(?:imagen|image|img|foto|referencia)?\s*{NUM}", low)
    if m:
        seq = int(m.group(1))
        if resolve is not None and not resolve(seq):
            req.unresolved_refs.append(seq)
        else:
            req.style_ref = seq
    pieces = [(c, k > 0) for big in split_clauses(text) for k, c in enumerate(split_conjunction(big))]   # k > 0: vino de «… y un …»
    for clause, via_and in pieces:
        words = _words(clause)
        spec, used, subject = parse_asset(clause, resolve)
        env, eused = parse_env(clause)
        if env:                                               # el lugar puede venir en la misma cláusula que el sujeto («un zorro en un bosque de noche»)
            req.env = req.env or env
            if spec and (spec.kind == "prop" or not subject) and eused >= used:
                spec = None                                   # «bosque de noche con árboles / con cielo rojo»: eso es del paisaje, no un activo aparte
        if via_and and spec and subject and spec.kind == "prop" and spec.params.get("kind") == "sword" and req.assets and req.assets[-1].kind == "humanoid":
            spec.kind, spec.params, spec.name = "humanoid", {"held": "sword"}, ""   # «un caballero con capa y una espada»: la espada es del personaje
            subject = False
        if spec and not subject:
            if req.assets:                                    # modificador: se suma al activo anterior
                prev = req.assets[-1]
                prev.params.update({k: v for k, v in spec.params.items() if k != "kind"})
                prev.colors.update(spec.colors)
                for k, v in spec.refs.items():
                    prev.refs.setdefault(k, v)
                prev.notes += spec.notes
                spec = None
            elif not (spec.params or spec.colors or spec.refs):
                spec = None
            else:
                spec.notes.append("no nombraste un sujeto: asumí un personaje")
        if spec:
            req.assets.append(spec)
        known = used | eused
        for i, w in enumerate(words):
            if i not in known and w not in STOP and not w.isdigit() and _color(w) is None and len(w) > 2 \
                    and not re.fullmatch(r"imagen|image|img|foto|referencia|estilo|style|plataforma|platform|juego|game|colores|colors|paleta|palette|forma|silueta|shape|fondo|background|escena|scene|lugar|ambiente|setting|cielo|sky|suelo|ground", w) \
                    and not (_lookup(L.PLATFORMS, w)):
                if w not in req.unparsed:
                    req.unparsed.append(w)
    for a in req.assets:
        for k, v in list(a.refs.items()):
            if resolve is not None and not resolve(v):      # una «imagen N» que no existe no se inventa: se informa
                req.unresolved_refs.append(v)
                a.notes.append(f"la imagen {v} no existe todavía")
                del a.refs[k]
    # toda «imagen N» nombrada tiene que terminar en algo: usada (estilo/colores/forma), inexistente, o «nombrada sin rol» (se avisa)
    mentioned = {int(m.group(1)) for m in re.finditer(rf"(?:imagen|image|img|foto|referencia)\s*{NUM}", low)} | {int(m.group(1)) for m in re.finditer(r"#\s*(\d+)", low)}
    consumed = {v for a in req.assets for v in a.refs.values()} | ({req.style_ref} if req.style_ref else set()) | set(req.unresolved_refs)
    for n in sorted(mentioned - consumed):
        if resolve is not None and not resolve(n):
            req.unresolved_refs.append(n)
        else:
            req.unused_refs.append(n)
    req.unresolved_refs = sorted(set(req.unresolved_refs))
    req.entendidas, req.unparsed = E.explicar(req.unparsed, original)
    return req
