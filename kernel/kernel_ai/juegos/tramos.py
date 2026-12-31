"""Mecánicas del plataformas y sus tramos de nivel. Cada tramo tiene una geometría que SOLO se cruza con su mecánica (techos bajos para que las otras no sirvan);
eso se comprueba en Godot jugando el tramo con ella y sin ella (`probar.py`).

Cifras de la física (levels.PHYS): un salto sube 145 px y avanza ~245; con techo bajo (70 px de aire) avanza ~120."""
from __future__ import annotations

from ..game import levels as L
from .recetas import EFECTOS

T = L.T
TECHO = L.PHYS["h"] + 70.0        # alto libre bajo un techo bajo


class Tramos(L._Builder):
    def __init__(self, seed: int, index: int, spec: dict):
        super().__init__(seed, index, spec)
        self.solids: list[dict] = []
        self.mech: list[dict] = []
        self.valores: dict = {}          # lo aprendido de cada mecánica de receta (recetas.py)

    def _solid(self, x: float, y: float, w: float, h: float):
        self.solids.append({"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1)})

    def _techo(self, x0: float, x1: float):
        self._solid(x0, -700.0, x1 - x0, self.y - TECHO + 700.0)

    def _mark(self, x: float, do: str, **mas):
        self.marks.append({"x": round(x, 1), "do": do, "hold": 0.42, **mas})

    def _obj(self, tipo: str, **d):
        self.mech.append({"type": tipo, **{k: round(v, 1) for k, v in d.items()}})

    # -------------------------------------------------------------- un tramo por mecánica
    def doble_salto(self):
        """Un escalón de 4 casillas."""
        self.flat(5)
        x, y = self.x, self.y
        self._mark(x - 110, "double")
        self.y = y - 4 * T
        self.flat(6)
        self.y = y                                              # del otro lado se baja dejándose caer
        self.flat(4)                                            # lugar para aterrizar antes de lo que venga
        self._obj("doble_salto")

    def impulso(self):
        """Foso de 5 casillas bajo un techo bajo."""
        self.flat(5)
        x = self.x
        self._techo(x - 2 * T, x + 7 * T)
        self._mark(x - 6, "dash")
        self.x += 5 * T
        self.flat(5)
        self._obj("impulso")

    def planear(self):
        """Foso de 11 casillas hacia un suelo 3 casillas más abajo."""
        self.flat(5)
        x, y = self.x, self.y
        self._mark(x - 6, "glide")
        self.x += 11 * T
        self.y = y + 3 * T
        self.flat(7, motes=False)
        for _ in range(3):                                      # vuelta a la altura de partida, escalón por escalón
            self.step_up(1.0)
            self.flat(4, motes=False)
        self._obj("planear")

    def trepar(self):
        """Una pared de 6 casillas con enredadera."""
        self.flat(5)
        x, y = self.x, self.y
        self._mark(x - 40, "climb", top=round(y - 6 * T, 1))
        self._obj("trepar", x=x - 34, y=y - 6 * T - 10, w=34, h=6 * T + 10)
        self.y = y - 6 * T
        self.flat(6)
        self.y = y
        self.flat(5)                                            # lugar para aterrizar antes de lo que venga

    def llave(self):
        self.flat(4)
        y = self.y
        px = self.x + 2 * T
        self.platforms.append({"x": px, "y": y - 1.75 * T, "w": 3 * T})
        self._mark(px - 92, "jump")
        self.flat(9)
        door = self.x
        self.flat(4)
        self._obj("llave", x=door, y=-700.0, w=40, h=y + 700.0, kx=px + 2.0 * T, ky=y - 1.75 * T - 34)

    def palanca(self):
        self.flat(5)
        x, y = self.x, self.y
        self._techo(x, x + 7 * T)
        self._obj("palanca", x=x, y=y, w=7 * T, lx=x - 2 * T, ly=y)
        self.x += 7 * T
        self.flat(5)

    def nadar(self):
        self.flat(5)
        x, y = self.x, self.y
        self._techo(x, x + 7 * T)
        self._obj("nadar", x=x, y=y + 10, w=7 * T, h=3 * T)
        self._mark(x + 7 * T - 40, "swim_out")
        self.x += 7 * T
        self.flat(6)

    def farol(self):
        self.flat(5)
        x, y = self.x, self.y
        self._techo(x, x + 7 * T)
        self._mark(x - 2 * T, "lamp")
        self._obj("farol", x=x, y=y, w=7 * T)
        self.x += 7 * T
        self.flat(5)


    # -------------------------------------------------------------- tramos de las mecánicas que Kernel aprende (su fuerza sale de `valores`)
    def trampolin(self):
        self.flat(6)
        x, y = self.x, self.y
        self._obj("trampolin", x=x - 190, y=y, valor=self.valores["trampolin"])
        self.y = y - 5 * T
        self.flat(6)
        self.y = y
        self.flat(5)

    def _foso_con_zona(self, tipo: str, casillas: int, **zona):
        self.flat(5)
        x, y = self.x, self.y
        self._mark(x - 6, "jump", hold=2.0)
        self._obj(tipo, valor=self.valores[tipo], **{"x": x - T, "y": y - 6 * T, "w": (casillas + 1) * T, "h": 9 * T, **zona})
        self.x += casillas * T
        self.flat(6)

    def viento(self):
        self._foso_con_zona("viento", 10)

    def gravedad(self):
        self._foso_con_zona("gravedad", 8)

    def turbo(self):
        self.flat(7)
        x, y = self.x, self.y
        self._mark(x - 6, "jump")
        self._obj("turbo", x=x - 5 * T, y=y, w=5 * T, valor=self.valores["turbo"])
        self.x += 7 * T
        self.flat(7)

    def portal(self):
        self.flat(6)
        x, y = self.x, self.y
        self._obj("portal", x=x - 3 * T, y=y, tx=x + 2 * T, ty=y - 7 * T, valor=self.valores["portal"])
        self.y = y - 7 * T
        self.flat(6)
        self.y = y
        self.flat(5)

    def plataforma(self):
        self.flat(5)
        x, y = self.x, self.y
        self._mark(x - 60, "ride", fin=round(x + 10 * T, 1))
        self._obj("plataforma", x=x, y=y, w=10 * T, valor=self.valores["plataforma"])
        self.x += 10 * T
        self.flat(6)


# id -> (nombre es, nombre en, expresión que la pide en un requisito, acción de entrada extra)
MECANICAS = {
    "doble_salto": ("Doble salto", "Double jump", r"doble salto|double[ -]jump|salt(?:a|ar) dos veces|jump twice", ""),
    "impulso": ("Impulso", "Dash", r"impuls\w*|dash\w*|esquiv\w*|dodg\w*|embest\w*", "dash"),
    "planear": ("Planear", "Glide", r"plane(?:a|ar|ando|o)\b|glid\w*|vol(?:ar|ando)|vuela\w*|alas|wings?|paracaídas|fly(?:ing)?", ""),
    "trepar": ("Trepar", "Climb", r"trep\w*|escal(?:a|ar|ando|ada)\b|climb\w*|enredaderas?|vines?|sogas?|ropes?|escaleras?|ladders?", ""),
    "llave": ("Llaves y puertas", "Keys and doors", r"llaves?|puertas?|cerraduras?|keys?|doors?|locks?", ""),
    "palanca": ("Palancas y puentes", "Levers and bridges", r"palancas?|puentes?|interruptor\w*|levers?|bridges?|switch(?:es)?|mecanismos?", ""),
    "nadar": ("Nadar", "Swim", r"nad(?:a|ar|ando)\b(?! de| que| más)|swim\w*|bucea\w*|bucear|div(?:e|ing)\b|agua|water|ríos?|lagos?|mar|océano|ocean|inundad\w*|marea\w*", ""),
    "farol": ("Farol que hace real", "Lantern of truth", r"farol\w*|linternas?|lámparas?|lantern\w*|lamps?|invisibles?|ocult\w*|hidden", "act"),
}

# lo que se le dice a quien juega la primera vez que aparece cada mecánica
PISTAS = {
    "doble_salto": ("Saltá otra vez en el aire.", "Jump again in mid-air."),
    "impulso": ("Saltá e impulsate (Shift o ➜) para cruzar.", "Jump and dash (Shift or ➜) to cross."),
    "planear": ("Mantené el salto al caer para planear.", "Hold jump while falling to glide."),
    "trepar": ("Mantené el salto sobre la enredadera para subir.", "Hold jump on the vine to climb."),
    "llave": ("Buscá la llave: abre la puerta.", "Find the key: it opens the door."),
    "palanca": ("La palanca tiende el puente.", "The lever lays the bridge."),
    "nadar": ("Nadá y saltá para salir del agua.", "Swim, and jump to get out of the water."),
    "farol": ("Encendé el farol (E o ✦): lo que ilumina se vuelve real.", "Light the lantern (E or ✦): what it lights becomes real."),
}

for _e, _v in EFECTOS.items():                  # las aprendidas se piden igual que las demás; su fuerza se aprende la primera vez
    MECANICAS[_e] = (_v[0], _v[1], _v[2], "")
    PISTAS[_e] = (_v[5], _v[6])
