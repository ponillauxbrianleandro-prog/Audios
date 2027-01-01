"""La escalera: cada nivel deja mirar menos. `ventana` es la fracción (ancho, alto) máxima que se ve en cada mirada."""
from __future__ import annotations

NIVELES = (
    {"n": 1, "clave": "al_lado", "nombre": "La referencia al lado, todo el tiempo", "completa": True, "ventana": (1.0, 1.0), "miradas": None},
    {"n": 2, "clave": "boton", "nombre": "El botón: solo se ve mientras se aprieta", "completa": False, "ventana": (0.5, 0.5), "miradas": None},
    {"n": 3, "clave": "cuarenta", "nombre": "40 miradas chicas", "completa": False, "ventana": (0.25, 0.25), "miradas": 40},
    {"n": 4, "clave": "dieciseis", "nombre": "16 miradas más chicas", "completa": False, "ventana": (1 / 6, 1 / 6), "miradas": 16},
    {"n": 5, "clave": "seis", "nombre": "6 miradas mínimas", "completa": False, "ventana": (1 / 8, 1 / 8), "miradas": 6},
    {"n": 6, "clave": "vistazo", "nombre": "Un solo vistazo, borroso", "completa": False, "ventana": (0.0, 0.0), "miradas": 1, "vistazo": 48},
    {"n": 7, "clave": "posiciones", "nombre": "Solo posiciones (ojos, frente, nariz, hombros…)", "completa": False, "ventana": (0.0, 0.0), "miradas": 0, "posiciones": True},
    {"n": 8, "clave": "ciego", "nombre": "A ciegas: entrega y recién ahí se compara", "completa": False, "ventana": (0.0, 0.0), "miradas": 0},
)
FINAL = NIVELES[-1]["n"]
VENTANA_MIN = 24
# Los cinco pasos del pedido: al lado → botón → pocas miradas chicas → vistazo → a ciegas (la referencia recién se ve al entregar).
PASOS_CINCO = (1, 2, 5, 6, FINAL)
NOMBRE_PASO = ("La referencia al lado", "Solo mientras se aprieta el botón", "Pocas miradas chicas", "Un solo vistazo", "A ciegas: se compara al entregar")


def nivel(n: int) -> dict:
    return NIVELES[n - 1]


def ventana_px(n: int, w: int, h: int) -> tuple:
    fx, fy = nivel(n)["ventana"]
    if not fx:
        return 0, 0
    return min(w, max(VENTANA_MIN, int(round(w * fx)))), min(h, max(VENTANA_MIN, int(round(h * fy))))


def mosaico(n: int, w: int, h: int) -> list:
    """Las ventanas [x0, y0, x1, y1] que cubren la imagen entera con el tamaño del nivel."""
    vw, vh = ventana_px(n, w, h)
    if not vw:
        return []
    xs = list(range(0, max(1, w - vw + 1), vw))
    ys = list(range(0, max(1, h - vh + 1), vh))
    if xs[-1] + vw < w:
        xs.append(w - vw)
    if ys[-1] + vh < h:
        ys.append(h - vh)
    return [[x, y, x + vw, y + vh] for y in ys for x in xs]
