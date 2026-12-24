"""Léxico es/en para el parser de pedidos (reglas, sin LLM). Cada entrada: palabra → valor. Las palabras sin entrada NO se inventan:
el parser las devuelve en `unparsed` para que la interfaz pregunte."""
from __future__ import annotations

COLORS = {  # nombre -> hex (tonos «de dibujo», no puros)
    "rojo": "#c8332f", "roja": "#c8332f", "red": "#c8332f", "carmesí": "#a3202a", "crimson": "#a3202a",
    "azul": "#3a63c4", "blue": "#3a63c4", "celeste": "#6fb7e8", "sky": "#6fb7e8", "turquesa": "#2fb5a8", "turquoise": "#2fb5a8", "cyan": "#38b6d8",
    "verde": "#4e9a46", "green": "#4e9a46", "lima": "#9acd32", "lime": "#9acd32", "esmeralda": "#2f8f5b", "emerald": "#2f8f5b",
    "amarillo": "#e6c229", "amarilla": "#e6c229", "yellow": "#e6c229", "dorado": "#d4a62a", "dorada": "#d4a62a", "golden": "#d4a62a", "gold": "#d4a62a",
    "naranja": "#e5822b", "orange": "#e5822b", "anaranjado": "#e5822b",
    "violeta": "#7a4fb5", "morado": "#7a4fb5", "morada": "#7a4fb5", "purple": "#7a4fb5", "violet": "#7a4fb5", "lila": "#b394d9", "lilac": "#b394d9",
    "rosa": "#e58bb0", "rosado": "#e58bb0", "pink": "#e58bb0", "magenta": "#c2338f", "fucsia": "#c2338f",
    "marrón": "#7a4a2b", "marron": "#7a4a2b", "café": "#7a4a2b", "cafe": "#7a4a2b", "brown": "#7a4a2b", "castaño": "#6b4226", "chestnut": "#6b4226",
    "negro": "#26232b", "negra": "#26232b", "black": "#26232b", "gris": "#8a8d94", "grey": "#8a8d94", "gray": "#8a8d94", "plateado": "#b8bdc6", "silver": "#b8bdc6",
    "blanco": "#f1eee8", "blanca": "#f1eee8", "white": "#f1eee8", "beige": "#d9c7a3", "crema": "#efe3c6", "cream": "#efe3c6",
    "bordó": "#7b1e2b", "bordo": "#7b1e2b", "burgundy": "#7b1e2b", "coral": "#ee7766", "salmón": "#f08c75", "salmon": "#f08c75",
    "ocre": "#c8902c", "mostaza": "#cfa22a", "oliva": "#7a7a2e", "olive": "#7a7a2e", "índigo": "#4b3fa0", "indigo": "#4b3fa0",
    "caqui": "#a89563", "khaki": "#a89563", "turquesa oscuro": "#1f8079", "petróleo": "#1e5a68", "petroleo": "#1e5a68",
}
HAIR_COLOR_WORDS = {"pelirrojo": "#b5471f", "pelirroja": "#b5471f", "redhead": "#b5471f", "ginger": "#b5471f", "rubio": "#e0b94a", "rubia": "#e0b94a", "blonde": "#e0b94a",
                    "moreno": "#2e2118", "morocho": "#2e2118", "morena": "#2e2118", "castaño": "#6b4226", "brunette": "#4a3020", "canoso": "#b9b9bd", "canosa": "#b9b9bd",
                    "gray-haired": "#b9b9bd", "peliblanco": "#e8e6e1", "white-haired": "#e8e6e1"}
SKIN = {"piel clara": "#f2c9a5", "piel oscura": "#8d5a3b", "piel morena": "#b07b55", "pale": "#f4d6bf", "light skin": "#f2c9a5", "dark skin": "#8d5a3b", "tan": "#c58f62",
        "verde": "#7fb069", "orco": "#7a9a4a", "orc": "#7a9a4a", "goblin": "#8bb34f"}

HUMANOID_WORDS = {"personaje": {}, "character": {}, "héroe": {}, "heroe": {}, "hero": {}, "heroína": {}, "heroina": {}, "humano": {}, "human": {}, "niño": {}, "niña": {}, "kid": {}, "boy": {}, "girl": {},
                  "chico": {}, "chica": {}, "hombre": {}, "mujer": {}, "man": {}, "woman": {}, "aldeano": {"outfit": "overalls"}, "villager": {"outfit": "overalls"},
                  "caballero": {"outfit": "armor", "hat": "helmet", "held": "sword"}, "knight": {"outfit": "armor", "hat": "helmet", "held": "sword"},
                  "guerrero": {"outfit": "armor", "held": "axe", "build": "stocky"}, "warrior": {"outfit": "armor", "held": "axe", "build": "stocky"},
                  "mago": {"outfit": "robe", "hat": "pointed", "held": "staff"}, "maga": {"outfit": "robe", "hat": "pointed", "held": "staff"}, "wizard": {"outfit": "robe", "hat": "pointed", "held": "staff"},
                  "bruja": {"outfit": "robe", "hat": "pointed", "held": "wand", "hair": "long"}, "witch": {"outfit": "robe", "hat": "pointed", "held": "wand", "hair": "long"},
                  "rey": {"hat": "crown", "outfit": "robe"}, "king": {"hat": "crown", "outfit": "robe"}, "reina": {"hat": "crown", "outfit": "dress"}, "queen": {"hat": "crown", "outfit": "dress"},
                  "princesa": {"hat": "crown", "outfit": "dress", "hair": "long"}, "princess": {"hat": "crown", "outfit": "dress", "hair": "long"},
                  "arquero": {"held": "bow"}, "archer": {"held": "bow"}, "aventurero": {"outfit": "tunic"}, "adventurer": {"outfit": "tunic"}, "granjero": {"outfit": "overalls", "hat": "cap"}, "farmer": {"outfit": "overalls", "hat": "cap"}}
CREATURES = {"zorro": "fox", "fox": "fox", "gato": "cat", "gata": "cat", "cat": "cat", "perro": "dog", "dog": "dog", "conejo": "rabbit", "rabbit": "rabbit", "bunny": "rabbit", "oso": "bear", "bear": "bear"}
BLOBS = {"slime": "slime", "limo": "slime", "gelatina": "slime", "fantasma": "ghost", "ghost": "ghost", "hongo": "mushroom", "mushroom": "mushroom", "pájaro": "bird", "pajaro": "bird", "ave": "bird", "bird": "bird"}
PROPS = {"árbol": "tree", "arbol": "tree", "tree": "tree", "pino": "pine", "pine": "pine", "arbusto": "bush", "bush": "bush", "roca": "rock", "piedra": "rock", "rock": "rock", "stone": "rock",
         "casa": "house", "house": "house", "cabaña": "house", "cofre": "chest", "chest": "chest", "tesoro": "chest", "treasure": "chest", "poción": "potion", "pocion": "potion", "potion": "potion",
         "moneda": "coin", "coin": "coin", "gema": "gem", "gem": "gem", "cristal": "gem", "crystal": "gem", "caja": "crate", "crate": "crate", "flor": "flower", "flower": "flower",
         "nube": "cloud", "cloud": "cloud", "espada": "sword", "sword": "sword"}
ROLE_WORDS = {"enemigos": "enemy", "villanos": "enemy", "enemies": "enemy", "aliados": "ally", "allies": "ally", "jefes": "boss", "bosses": "boss", "mascotas": "pet", "pets": "pet", "principal": "main", "protagonista": "main", "main": "main", "hero": "main", "héroe": "main", "enemigo": "enemy", "enemy": "enemy", "villano": "enemy", "villain": "enemy",
              "secundario": "secondary", "secondary": "secondary", "npc": "npc", "aliado": "ally", "ally": "ally", "jefe": "boss", "boss": "boss", "mascota": "pet", "pet": "pet", "compañero": "ally"}
HAIR = {"corto": "short", "short": "short", "largo": "long", "long": "long", "puntiagudo": "spiky", "spiky": "spiky", "pinchudo": "spiky", "coleta": "ponytail", "ponytail": "ponytail",
        "calvo": "bald", "bald": "bald", "rapado": "bald", "pelado": "bald", "carré": "bob", "bob": "bob", "melena": "long"}
OUTFIT = {"túnica": "tunic", "tunica": "tunic", "tunic": "tunic", "túnica larga": "robe", "toga": "robe", "robe": "robe", "armadura": "armor", "armor": "armor", "armour": "armor",
          "vestido": "dress", "dress": "dress", "overol": "overalls", "overoles": "overalls", "overalls": "overalls", "mono": "overalls"}
HELD = {"espada": "sword", "sword": "sword", "bastón": "staff", "baston": "staff", "staff": "staff", "escudo": "shield", "shield": "shield", "arco": "bow", "bow": "bow",
        "hacha": "axe", "axe": "axe", "antorcha": "torch", "torch": "torch", "varita": "wand", "wand": "wand"}
HAT = {"sombrero": "pointed", "hat": "pointed", "casco": "helmet", "helmet": "helmet", "corona": "crown", "crown": "crown", "gorra": "cap", "cap": "cap"}
BUILD = {"delgado": "slim", "delgada": "slim", "flaco": "slim", "slim": "slim", "thin": "slim", "fornido": "stocky", "fornida": "stocky", "robusto": "stocky", "gordo": "stocky",
         "stocky": "stocky", "strong": "stocky", "musculoso": "stocky"}
POSE = {"corriendo": "run", "running": "run", "run": "run", "saltando": "jump", "jumping": "jump", "jump": "jump", "atacando": "attack", "attacking": "attack", "attack": "attack",
        "saludando": "wave", "waving": "wave", "wave": "wave", "festejando": "cheer", "celebrando": "cheer", "cheering": "cheer", "caminando": "walk", "walking": "walk", "walk": "walk",
        "quieto": "idle", "parado": "idle", "idle": "idle", "standing": "idle", "brincando": "jump", "trotando": "run", "andando": "walk",
        "peleando": "attack", "golpeando": "attack", "bailando": "cheer", "dancing": "cheer", "saludo": "wave"}
# palabras de accesorio a las que se les puede asignar color: nombre -> rol de paleta
COLORABLE = {"capa": "cape", "cape": "cape", "cloak": "cape", "túnica": "outfit", "tunica": "outfit", "tunic": "outfit", "vestido": "outfit", "dress": "outfit", "armadura": "outfit",
             "armor": "outfit", "robe": "outfit", "toga": "outfit", "overol": "outfit", "sombrero": "hat", "hat": "hat", "casco": "hat", "helmet": "hat", "gorra": "hat", "cap": "hat",
             "pelo": "hair", "cabello": "hair", "hair": "hair", "pantalón": "pants", "pantalon": "pants", "pants": "pants", "botas": "boots", "boots": "boots", "ojos": "eyes", "eyes": "eyes",
             "piel": "skin", "skin": "skin", "pelaje": "fur", "fur": "fur", "cuerpo": "fur", "body": "fur", "espada": "blade", "sword": "blade"}
BIOMES = {"bosque": "forest", "forest": "forest", "selva": "jungle", "jungle": "jungle", "desierto": "desert", "desert": "desert", "nieve": "snow", "nevado": "snow", "snow": "snow",
          "playa": "beach", "beach": "beach", "montaña": "mountain", "montañas": "mountain", "mountain": "mountain", "mountains": "mountain", "castillo": "castle", "castle": "castle",
          "cueva": "cave", "cave": "cave", "aldea": "village", "pueblo": "village", "village": "village", "pradera": "meadow", "meadow": "meadow", "campo": "meadow", "ciudad": "city", "city": "city",
          "mazmorra": "dungeon", "dungeon": "dungeon", "espacio": "space", "space": "space", "volcán": "volcano", "volcan": "volcano", "volcano": "volcano", "pantano": "swamp", "swamp": "swamp"}
TIMES = {"noche": "night", "nocturno": "night", "night": "night", "atardecer": "sunset", "ocaso": "sunset", "sunset": "sunset", "amanecer": "dawn", "dawn": "dawn", "mediodía": "day",
         "día": "day", "dia": "day", "day": "day", "oscuro": "dark", "dark": "dark", "tormenta": "storm", "storm": "storm"}
ORDINAL_REF = {"principal": "main"}
PLATFORMS = {"steam": "steam", "play store": "playstore", "google play": "playstore", "playstore": "playstore", "android": "playstore", "roblox": "roblox", "itch": "itch", "web": "web",
             "html5": "web", "ios": "appstore", "app store": "appstore", "switch": "switch"}
