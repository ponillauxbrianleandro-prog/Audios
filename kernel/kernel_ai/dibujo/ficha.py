"""El pedido en palabras -> ficha de diseño: números, palabras de una lista y colores. Es el único «input» del dibujante; no lleva imágenes."""
from __future__ import annotations

import copy
import re
import unicodedata

from ..lengua import glosario

PREDETERMINADA = {
    "nombre": "Vera", "edad": 31, "semilla": 7,
    "cuerpo": {"cintura": 0.90, "cadera": 1.05, "hombros": 0.95},
    "piel": "#d9a583",
    "pelo": {"largo": "hombros", "onda": 0.55, "volumen": 1.0, "raiz": "#3b281d", "puntas": "#c9a878", "mechones": 150},
    "ojos": "#6f8473",
    "ropa": {"remera": "#c9bda8", "campera": "#4f5b47", "largo_campera": "muslo", "pantalon": "#4a3f38", "botas": "#5a3b28", "cinturon": "#3a271b",
             "panuelo": "#8f4637", "bolso": "#7a5a37"},
}
MINIMO_EDAD = 21
COLORES = {"rosado": "#8a7670", "negro": "#1f1a19", "castaño": "#5a3a24", "castano": "#5a3a24", "marron": "#5a3b28", "rubio": "#c9a878", "rojo": "#8f3a30", "pelirrojo": "#a3502b",
           "gris": "#77777a", "blanco": "#e8e3da", "verde": "#4f5b47", "oliva": "#66683f", "azul": "#3d5570", "violeta": "#5b466b", "amarillo": "#c99b35",
           "naranja": "#b9672c", "beige": "#c9bda8", "crema": "#d9cfb8"}
PRENDAS = {"campera": "campera", "chaqueta": "campera", "abrigo": "campera", "remera": "remera", "camisa": "remera", "pantalon": "pantalon", "botas": "botas",
           "cinturon": "cinturon", "panuelo": "panuelo", "bufanda": "panuelo", "bolso": "bolso", "morral": "bolso", "ojos": "ojos"}


def _plano(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def desde_texto(texto: str) -> dict:
    """Lo que el texto no dice queda como en la ficha predeterminada. La edad nunca baja de la adulta mínima."""
    f = copy.deepcopy(PREDETERMINADA)
    t = _plano(texto or "")
    m = re.search(r"(\d{1,3})\s*(?:anos|years)", t)
    if m:
        f["edad"] = max(MINIMO_EDAD, min(90, int(m.group(1))))
    m = re.search(r"(?:se llama|llamad[ao])\s+([a-z]{2,20})", t)
    if m:
        f["nombre"] = m.group(1).title()
    for palabra, destino in PRENDAS.items():
        m = re.search(rf"\b{palabra}\s+(?:\w+\s+)?({'|'.join(map(_plano, COLORES))})\b", t)
        if m:
            color = COLORES[m.group(1)]
            if destino == "ojos":
                f["ojos"] = color
            else:
                f["ropa"][destino] = color
    m = re.search(rf"\b(?:pelo|cabello)\s+(?:\w+\s+)?({'|'.join(map(_plano, COLORES))})\b", t)
    if m:
        f["pelo"]["puntas"] = COLORES[m.group(1)]
        f["pelo"]["raiz"] = "#{:02x}{:02x}{:02x}".format(*(int(COLORES[m.group(1)][i:i + 2], 16) // 2 for i in (1, 3, 5)))
    for largo, patron in (("corto", r"pelo corto"), ("largo", r"pelo largo"), ("hombros", r"hombros")):
        if re.search(patron, t):
            f["pelo"]["largo"] = largo
    if re.search(r"pelo (?:\w+ )?lacio", t):
        f["pelo"]["onda"] = 0.05
    if re.search(r"pelo (?:\w+ )?(?:ondulado|enrulado|rizado)", t):
        f["pelo"]["onda"] = 0.75
    if re.search(r"\b(?:sin (?:campera|abrigo|chaqueta)|solo (?:una )?remera)\b", t):
        f["ropa"]["conjunto"] = "remera"
    if re.search(r"\b(?:faja|pano cruzado|tela cruzada)\b", t):
        f["ropa"]["faja"] = True
    if re.search(r"\bmanchad[ao]s? de (?:sangre|rojo)\b", t):
        f["manchas"] = 1.0
    if re.search(r"\b(?:despeinad[ao]|revuelto|desmechado)\b", t):
        f["pelo"]["despeinado"] = 1.0
        f["pelo"]["raiz"] = "#{:02x}{:02x}{:02x}".format(*(int(int(f["pelo"]["raiz"][i:i + 2], 16) * 0.55) for i in (1, 3, 5)))
    if re.search(r"\b(?:sudad[ao]|transpirad[ao]|piel humeda|mojad[ao])\b", t):
        f["humedad"] = 1.0
    if re.search(r"\b(?:mirada (?:cansada|intensa)|ojos entrecerrados)\b", t):
        f.setdefault("rasgos", {}).update({"ojo_abierto": -0.45, "ojo_grande": -0.05})
        f["mirada_alta"], f["cejas"] = 0.04, 0.55
    if re.search(r"\bgastad[ao]|percudid[ao]|sucia?\b", t):
        f["desgaste"] = 1.0
    f["terminos"] = glosario.aplicar(f, texto or "")
    return f
