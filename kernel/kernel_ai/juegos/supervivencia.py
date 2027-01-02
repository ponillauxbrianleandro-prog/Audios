"""«La Raíz»: el juego de supervivencia y disparos que Kernel arma entero. Personaje, criaturas, armas, sonidos, historia y mundo salen de
acá (nada se baja): se escribe un proyecto Godot, lo juega un robot y solo si la partida se puede terminar se da por probado."""
from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path

import numpy as np

from ..core import jsonio, synth
from ..game import godot_project as GP
from ..lengua.glosario import plano

PLANTILLAS = Path(__file__).parent / "godot_supervivencia"
PIDE = r"\b(supervivencia|survival|disparos?|disparar|shooter|zombis?|zombies?|infectad\w+|parasit\w+)\b"

# La protagonista, personaje propio: adulta, con nombre y carácter. Lo aprobado en la hoja del proyecto o pedido en palabras manda sobre esto.
PROTAGONISTA = Path(__file__).resolve().parents[1] / "data" / "personajes" / "lena.json"


def protagonista() -> dict:
    return jsonio.read_json(PROTAGONISTA)


LUGARES = {"refugio": [0, 40], "camino": [-6, 26], "corral": [-20, 12], "pozo": [2, 8], "canada": [-32, -12], "molino": [22, -4],
           "huella": [16, -20], "estacion": [0, -38]}

ARMAS = [
    {"id": "clavera", "nombre": "Clavera", "color": "#6d6a55", "cargador": 12, "reserva": 48, "por_caja": 12, "recarga": 1.4, "cadencia": 0.28,
     "danio": 17, "dispersion": 0.012, "alcance": 42, "ruido": 18, "retroceso": 0.012, "destello": "#ffd9a0",
     "como": "Dispara clavos de alambrado con aire comprimido: la bomba de atrás sube la presión y el peine de abajo entra un clavo por vez."},
    {"id": "torno", "nombre": "Torno", "color": "#5a4433", "cargador": 3, "reserva": 12, "por_caja": 3, "recarga": 2.2, "cadencia": 0.9,
     "danio": 80, "dispersion": 0.004, "alcance": 55, "ruido": 11, "retroceso": 0.04, "destello": "#e8e2d0",
     "como": "Arpón de resorte: la manivela del costado tensa la ballesta de fleje. Pega fuerte, hace poco ruido y tarda en volver a cargar."},
    {"id": "chispa", "nombre": "Chispa", "color": "#3d5a63", "cargador": 6, "reserva": 18, "por_caja": 6, "recarga": 1.8, "cadencia": 0.55,
     "danio": 30, "dispersion": 0.020, "alcance": 14, "ruido": 24, "retroceso": 0.02, "destello": "#7fd0ff", "cadena": 2,
     "como": "Un condensador de bomba de agua se carga y descarga por dos electrodos; el rayo salta de un animal a los que tiene al lado."},
]

# nombre, vida, radio, largo, alto, paso, correr, alcance, ritmo, daño, vista, voz
ESPECIES = {
    "cimarron": ("Perro cimarrón", 40, 0.24, 1.00, 0.72, 1.5, 4.6, 1.25, 1.1, 7, 17, "perro", {"manada": True}),
    "parasitado": ("Can parasitado", 60, 0.25, 1.05, 0.74, 1.4, 4.9, 1.35, 1.05, 9, 16, "perro", {"manada": True, "oido": 1.2}),
    "muerto": ("Can muerto", 75, 0.23, 0.98, 0.66, 0.9, 3.4, 1.20, 1.25, 10, 11, "perro", {"manada": True, "oido": 1.6}),
    "mastin": ("Mastín abierto", 480, 0.52, 1.90, 1.35, 1.6, 4.4, 2.20, 1.6, 18, 30, "bestia", {"jefe": True, "oido": 2.0}),
    "ciervo": ("Ciervo infectado", 90, 0.34, 1.45, 1.35, 1.3, 5.4, 1.70, 1.35, 12, 15, "ciervo", {"herbivoro": True}),
    "jabali": ("Jabalí infectado", 110, 0.36, 1.25, 0.90, 1.1, 4.8, 1.50, 1.3, 13, 12, "jabali", {"herbivoro": True}),
    "vaca": ("Vaca infectada", 190, 0.52, 1.90, 1.55, 0.8, 3.6, 2.00, 1.7, 16, 12, "vaca", {"herbivoro": True}),
}


def especies() -> dict:
    claves = ("nombre", "vida", "radio", "largo", "alto", "paso", "correr", "alcance", "ritmo", "danio", "vista", "voz")
    return {k: {**dict(zip(claves, v[:-1])), **v[-1]} for k, v in ESPECIES.items()}


def historia(nombre: str, semilla: int) -> dict:
    N = nombre

    def d(quien, dice):
        return {"quien": quien, "dice": dice.replace("{n}", N)}

    return {
        "titulo": "La Raíz", "semilla": semilla, "lugares": LUGARES, "armas": ARMAS,
        "capitulos": [
            {"titulo": "Día 1 · El corral abierto", "momento": "tarde", "inicio": "refugio", "meta": "corral",
             "objetivo": "Volvé al corral y encontrá el collar de Tadeo",
             "entrada": [
                 d(N, "Cuarenta días de cuarentena y el valle sigue oliendo a perro mojado."),
                 d("Radio · Ingeniera Sosa", "{n}, tu hermano no volvió anoche. La última señal de su collar sale del corral viejo."),
                 d(N, "El corral que abrí yo. Claro. ¿Dónde más."),
                 d("Radio · Ingeniera Sosa", "La jauría anda por el camino. Si disparás, te oyen. El Torno hace menos ruido que la Clavera."),
                 d(N, "Y los perros sanos no tienen la culpa. Los otros ya no son perros."),
             ],
             "enemigos": [{"especie": "cimarron", "en": "camino", "cuantos": 2, "ronda": True}, {"especie": "cimarron", "en": "corral", "cuantos": 3}],
             "objetos": [{"en": "refugio", "que": "venda", "dx": 1.2, "dz": -3.5}, {"en": "camino", "que": "municion", "dx": 2},
                         {"en": "corral", "que": "chatarra", "dx": -2}, {"en": "pozo", "que": "municion"}, {"en": "corral", "que": "venda", "dx": 3, "dz": 2}]},
            {"titulo": "Día 2 · El molino en la niebla", "momento": "niebla", "inicio": "corral", "meta": "molino",
             "objetivo": "Seguí las huellas hasta el molino",
             "entrada": [
                 d(N, "El collar estaba enterrado hasta la hebilla. Algo lo arrastró hacia el molino."),
                 d("Radio · Ingeniera Sosa", "Los análisis dan raíz en los rumiantes. Un ciervo quieto no es un ciervo sano."),
                 d(N, "¿Y si no me acerco?"),
                 d("Radio · Ingeniera Sosa", "Si lo herís y no cae, se abre. Apuntale a la cabeza: ahí tiene el nudo."),
             ],
             "enemigos": [{"especie": "ciervo", "en": "pozo", "cuantos": 1}, {"especie": "parasitado", "en": "molino", "cuantos": 3},
                          {"especie": "jabali", "en": "canada", "cuantos": 1, "ronda": True}, {"especie": "parasitado", "en": "huella", "cuantos": 2, "ronda": True}],
             "objetos": [{"en": "pozo", "que": "municion", "dx": -3}, {"en": "pozo", "que": "venda", "dx": 3}, {"en": "molino", "que": "chatarra", "dx": 5},
                         {"en": "molino", "que": "municion", "dx": 6, "dz": 1}, {"en": "huella", "que": "chatarra"}, {"en": "canada", "que": "venda"}]},
            {"titulo": "Día 3 · La estación sanitaria", "momento": "noche", "inicio": "molino", "meta": "estacion", "matar_jefe": True,
             "objetivo": "Matá al Mastín y entrá a la estación (L: linterna)",
             "entrada": [
                 d("Tadeo · por la radio", "{n}... no vengas por la puerta. Está echado en la puerta."),
                 d(N, "Te encierro una vez y mirá cómo te ponés."),
                 d("Tadeo · por la radio", "La raíz salió de acá. De los frascos de la estación, no del corral. ¿Me oís? No fue el corral."),
                 d(N, "... Después me lo repetís. Con la puerta abierta."),
             ],
             "enemigos": [{"especie": "muerto", "en": "huella", "cuantos": 3}, {"especie": "vaca", "en": "canada", "cuantos": 1},
                          {"especie": "mastin", "en": "estacion", "cuantos": 1}, {"especie": "muerto", "en": "estacion", "cuantos": 2, "ronda": True}],
             "objetos": [{"en": "molino", "que": "venda", "dx": 4, "dz": 3}, {"en": "molino", "que": "municion", "dx": 4, "dz": -3},
                         {"en": "huella", "que": "municion", "dx": 2}, {"en": "huella", "que": "venda", "dx": -2},
                         {"en": "estacion", "que": "municion", "dx": 10, "dz": 6}, {"en": "estacion", "que": "municion", "dx": -10, "dz": 6}]},
        ],
        "final": f"La puerta de la estación cede. Tadeo está vivo, flaco y furioso. La culpa no era toda de {N}; el valle todavía no lo sabe.",
        "capturas": [
            {"nombre": "jauria", "capitulo": 0, "jugadora": "camino", "mira": "corral", "criaturas": 3, "apunta": False, "arma": 0},
            {"nombre": "apuntando", "capitulo": 1, "jugadora": "pozo", "mira": "molino", "criaturas": 3, "apunta": True, "arma": 1},
            {"nombre": "molino", "capitulo": 1, "jugadora": "huella", "mira": "molino", "criaturas": 0, "apunta": False, "arma": 2},
            {"nombre": "mastin", "capitulo": 2, "jugadora": "huella", "mira": "estacion", "criaturas": 2, "apunta": False, "arma": 0, "primero": ["mastin"]},
            {"nombre": "rumiantes", "capitulo": 2, "jugadora": "canada", "mira": "huella", "criaturas": 2, "apunta": False, "arma": 1, "primero": ["vaca", "muerto"]},
            {"nombre": "bestias", "capitulo": 1, "jugadora": "canada", "mira": "pozo", "criaturas": 2, "apunta": False, "arma": 0, "primero": ["jabali", "ciervo"]},
        ],
    }


# ------------------------------------------------------------------------------------------------ sonido
SR = synth.SR


def _filtro(x: np.ndarray, bajo: float = 0.0, alto: float = 0.0) -> np.ndarray:
    """Filtro por FFT: corta debajo de `bajo` y encima de `alto` (Hz)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    g = np.ones_like(f)
    if bajo:
        g *= (f / bajo) ** 2 / (1 + (f / bajo) ** 2)
    if alto:
        g /= 1 + (f / alto) ** 4
    return np.fft.irfft(X * g, len(x))


def _golpe(dur: float, semilla: int, caida: float, bajo: float = 0.0, alto: float = 0.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    n = _filtro(np.random.default_rng(semilla).standard_normal(len(t)), bajo, alto)
    return n / (np.abs(n).max() + 1e-9) * np.exp(-caida * t)


def _seno(frec, dur: float, caida: float = 0.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(frec, t.shape)) / SR) * np.exp(-caida * t)


def _sumar(*partes) -> np.ndarray:
    """[(segundo, señal, ganancia)] -> mezcla normalizada, sin clics en los bordes."""
    n = max(int(t * SR) + len(x) for t, x, _ in partes)
    y = np.zeros(n)
    for t, x, g in partes:
        i = int(t * SR)
        y[i:i + len(x)] += x * g
    borde = min(len(y) // 2, int(0.004 * SR))
    y[:borde] *= np.linspace(0, 1, borde)
    y[-borde * 4:] *= np.linspace(1, 0, len(y[-borde * 4:]))
    return y / (np.abs(y).max() + 1e-9) * 0.85


def _voz(semilla: int, dur: float, tono: float, aspereza: float, formantes: tuple, caida_tono: float = 0.3) -> np.ndarray:
    """Garganta: pulsos glotales con temblor, pasados por los formantes del animal."""
    r = np.random.default_rng(semilla)
    n = int(dur * SR)
    t = np.arange(n) / SR
    temblor = np.interp(t, np.linspace(0, dur, int(dur * 40) + 2), r.normal(0, aspereza, int(dur * 40) + 2))
    f = tono * (1 - caida_tono * t / dur) * (1 + temblor)
    fuente = ((np.cumsum(f) / SR) % 1.0) * 2 - 1 + aspereza * r.standard_normal(n)
    X = np.fft.rfft(fuente)
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    g = sum(a / (1 + ((fr - c) / w) ** 2) for c, w, a in formantes)
    y = np.fft.irfft(X * g, n)
    return y / (np.abs(y).max() + 1e-9) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.6


VOCES = {"perro": (260, 0.16, ((620, 120, 1.0), (1300, 200, 0.6), (2600, 300, 0.25)), 0.35, 0.34),
         "bestia": (82, 0.28, ((320, 90, 1.0), (780, 150, 0.7), (1900, 300, 0.25)), 1.1, 0.30),
         "ciervo": (420, 0.09, ((800, 140, 1.0), (1700, 220, 0.6), (3100, 300, 0.2)), 0.7, 0.45),
         "jabali": (150, 0.35, ((450, 120, 1.0), (1100, 200, 0.7), (2400, 400, 0.3)), 0.4, 0.2),
         "vaca": (135, 0.06, ((380, 100, 1.0), (900, 150, 0.5), (2300, 300, 0.15)), 1.3, 0.25)}


def sonidos(destino: Path, semilla: int = 11) -> list[str]:
    s = semilla
    out: dict[str, np.ndarray] = {}
    out["tiro_clavera"] = _sumar((0, _golpe(0.16, s, 34, 900, 7000), 0.9), (0, _seno(np.linspace(190, 70, int(0.12 * SR)), 0.12, 24), 0.8),
                                 (0.015, _seno(2350, 0.08, 55), 0.25))
    out["tiro_torno"] = _sumar((0, _seno(np.linspace(140, 92, int(0.5 * SR)) * (1 + 0.04 * _seno(38, 0.5)), 0.5, 7), 0.9),
                               (0, _golpe(0.07, s + 1, 60, 1200), 0.7), (0.02, _golpe(0.35, s + 2, 9, 2500, 9000), 0.3))
    chasquidos = [(k * 0.017, _golpe(0.012, s + 20 + k, 300, 2000), 1.0 - k * 0.07) for k in range(11)]
    out["tiro_chispa"] = _sumar((0, _seno(np.linspace(1900, 240, int(0.25 * SR)), 0.25, 13), 0.5), (0, _golpe(0.22, s + 3, 15, 3500), 0.5), *chasquidos)
    clic = lambda k, f: _sumar((0, _golpe(0.03, s + k, 140, f), 1.0), (0, _seno(f * 1.4, 0.04, 90), 0.3))
    out["recarga_clavera"] = _sumar((0, clic(4, 1200), 0.8), *[(0.22 + k * 0.28, _golpe(0.2, s + 30 + k, 11, 500, 2600), 0.6) for k in range(3)], (1.15, clic(5, 2000), 1.0))
    out["recarga_torno"] = _sumar(*[(k * 0.14, clic(40 + k, 900 + 70 * k), 0.5 + 0.03 * k) for k in range(13)], (1.95, clic(6, 600), 1.0))
    zumbido = np.linspace(180, 1500, int(1.5 * SR))
    out["recarga_chispa"] = _sumar((0, clic(7, 1500), 0.8), (0.15, _seno(zumbido, 1.5) * np.linspace(0, 1, len(zumbido)), 0.35), (1.68, clic(8, 2600), 1.0))
    out["vacio"] = _sumar((0, clic(9, 1800), 0.5))
    out["tomar"] = _sumar((0, clic(10, 1000), 0.7), (0.07, _seno(880, 0.12, 18), 0.5), (0.13, _seno(1318, 0.18, 14), 0.4))
    out["venda"] = _sumar(*[(k * 0.17, _golpe(0.14, s + 50 + k, 14, 1500, 6000), 0.5) for k in range(4)])
    out["herida"] = _sumar((0, _voz(s + 60, 0.28, 330, 0.05, ((700, 120, 1.0), (1200, 150, 0.8), (2900, 300, 0.3)), 0.35), 0.9), (0, _golpe(0.1, s + 61, 45, 0, 900), 0.6))
    for i, (nombre, (tono, aspero, formantes, dur, caida)) in enumerate(VOCES.items()):
        out[f"voz_{nombre}"] = _sumar((0, _voz(s + 70 + i, dur, tono, aspero, formantes, caida), 1.0))
        out[f"muere_{nombre}"] = _sumar((0, _voz(s + 80 + i, dur * 1.6, tono * 1.15, aspero * 1.3, formantes, 0.65), 1.0), (dur * 1.4, _golpe(0.3, s + 90 + i, 14, 0, 500), 0.7))
    out["transforma"] = _sumar((0, _voz(s + 95, 1.4, 65, 0.4, ((250, 80, 1.0), (900, 200, 0.6)), -0.8), 0.8),
                               *[(0.1 + k * 0.13, _golpe(0.07, s + 100 + k, 55, 300, 2500), 0.8) for k in range(8)])
    out["victoria"] = _sumar(*[(k * 0.35, _seno(synth.hz(m), 2.4 - k * 0.35, 1.6), 0.6) for k, m in enumerate((50, 57, 62, 66, 69))])
    # música de tensión: pulso grave como latido y dos notas que baten; el bucle cierra justo porque todo entra en 8 s
    largo = 8.0
    t = np.arange(int(largo * SR)) / SR
    cama = 0.35 * np.sin(2 * np.pi * 55.0 * t) + 0.25 * np.sin(2 * np.pi * 58.25 * t) + 0.08 * np.sin(2 * np.pi * 233.0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
    latido = _seno(np.linspace(80, 40, int(0.22 * SR)), 0.22, 16)
    for k in range(10):
        for dt, g in ((0.0, 0.8), (0.24, 0.5)):
            i = int((k * 0.8 + dt) * SR)
            cama[i:i + len(latido)] += latido[:len(cama) - i] * g
    out["tension"] = cama / np.abs(cama).max() * 0.8
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, x in out.items():
        synth.write_wav(destino / f"{nombre}.wav", x)
    from . import mundo
    mundo.ambiente(destino / "ambiente.wav", semilla=s)
    return sorted([*out, "ambiente"])


# ------------------------------------------------------------------------------------------------ proyecto
_TECLAS = {"izquierda": ("A", "Left"), "derecha": ("D", "Right"), "adelante": ("W", "Up"), "atras": ("S", "Down"), "correr": ("Shift",),
           "recargar": ("R",), "curar": ("H",), "arma_siguiente": ("Q",), "arma_1": ("1",), "arma_2": ("2",), "arma_3": ("3",), "linterna": ("L",),
           "disparar": ("F", "raton1", "joy_a7"), "apuntar": ("C", "raton2")}
_CODIGOS = {"Left": 4194319, "Up": 4194320, "Right": 4194321, "Down": 4194322, "Shift": 4194325}


def _evento(tecla: str) -> str:
    if tecla.startswith("raton"):
        return ('Object(InputEventMouseButton,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,'
                f'"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"button_mask":0,"position":Vector2(0, 0),"global_position":Vector2(0, 0),'
                f'"factor":1.0,"button_index":{tecla[5:]},"canceled":false,"pressed":true,"double_click":false,"script":null)')
    if tecla.startswith("joy_a"):
        return f'Object(InputEventJoypadMotion,"resource_local_to_scene":false,"resource_name":"","device":-1,"axis":{tecla[5:]},"axis_value":1.0,"script":null)'
    codigo = _CODIGOS.get(tecla, ord(tecla[0]))
    return ('Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,'
            f'"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":{codigo},"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)')


def project_godot(titulo: str, renderer: str = "auto") -> str:
    rp = GP.renderer_plan(renderer)
    rico = rp["desktop"] != "gl_compatibility"
    L = ["; Proyecto generado por Kernel. Si lo regenerás, estos archivos se reemplazan; la partida (user://partida.json) no se toca.",
         "config_version=5", "", "[application]", "", f'config/name="{titulo}"', 'run/main_scene="res://main.tscn"',
         f'config/features=PackedStringArray("{GP.GODOT_FEATURES}", "{GP._FEATURE_NAME[rp["desktop"]]}")', "", "[display]", "",
         "window/size/viewport_width=1280", "window/size/viewport_height=720", 'window/stretch/mode="canvas_items"', 'window/stretch/aspect="expand"',
         "window/handheld/orientation=0", "", "[input]", ""]
    for accion, teclas in _TECLAS.items():
        L.append(f'{accion}={{\n"deadzone": 0.2,\n"events": [{", ".join(_evento(t) for t in teclas)}]\n}}')
    L += ["", "[input_devices]", "", "pointing/emulate_mouse_from_touch=false", "", "[physics]", "", '3d/physics_engine="Jolt Physics"', "",
          "[rendering]", "", f'renderer/rendering_method="{rp["desktop"]}"', f'renderer/rendering_method.mobile="{rp["mobile"]}"',
          f'renderer/rendering_method.web="{rp["web"]}"', "textures/vram_compression/import_etc2_astc=true",
          "anti_aliasing/quality/msaa_3d=2" if rico else "anti_aliasing/quality/msaa_3d=1",
          "lights_and_shadows/directional_shadow/size=4096" if rico else "lights_and_shadows/directional_shadow/size=2048", ""]
    return "\n".join(L)


ESCENA = '[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://scripts/main.gd" id="1"]\n\n[node name="Juego" type="Node3D"]\nscript = ExtResource("1")\n'

LEEME = """# {titulo}

Supervivencia y disparos en tercera persona. Generado entero por Kernel: {nombre}, los animales, las armas, los sonidos, la historia y el mundo.

Abrilo con Godot {godot} (Importar -> project.godot) y apretá F5.

## Controles
W A S D moverse · Shift correr · clic derecho o C apuntar · clic o F disparar · R recargar · H venda · Q o 1/2/3 cambiar de arma · L linterna.
En celular aparecen la palanca (mitad izquierda) y los botones.

## Armas
{armas}

## Cómo se sobrevive
Los tiros hacen ruido y llaman a la jauría. La cabeza es el punto débil (daño doble). Los herbívoros infectados huyen hasta que se los hiere:
entonces se transforman. Entre días, en el refugio, te curás, reponés y cada 3 de chatarra mejoran el arma que tenés en la mano.
"""


def escribir(carpeta: Path, *, ficha: dict | None = None, semilla: int = 11, detalle: float = 1.0, progress=None) -> dict:
    """Escribe el proyecto Godot completo en `carpeta`."""
    from ..dibujo import criaturas, modelo
    from . import vegetacion as V

    P = progress or (lambda *_: None)
    carpeta = Path(carpeta)
    ficha = copy.deepcopy(ficha) if ficha else protagonista()
    nombre = str(ficha.get("nombre") or "Lena")
    for sub in ("scripts", "datos", "art/mundo", "sfx"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    for gd in PLANTILLAS.glob("*.gd"):
        shutil.copyfile(gd, carpeta / "scripts" / gd.name)
    (carpeta / "main.tscn").write_text(ESCENA, encoding="utf-8")
    (carpeta / "project.godot").write_text(project_godot("La Raíz"), encoding="utf-8")
    (carpeta / "export_presets.cfg").write_text(GP.export_presets("La Raíz", "la-raiz", "org.kernel.laraiz"), encoding="utf-8")
    datos = historia(nombre, semilla)
    jsonio.write_json(carpeta / "datos" / "historia.json", datos)
    jsonio.write_json(carpeta / "datos" / "especies.json", especies())
    jsonio.write_json(carpeta / "data" / "game.json", {"slug": "la-raiz"})
    P(0.05, f"Armando a {nombre} con esqueleto y animaciones…")
    heroe = modelo.exportar(ficha, carpeta / "art" / "lena.glb")
    bichos = {}
    for i, especie in enumerate(ESPECIES):
        P(0.15 + 0.6 * i / len(ESPECIES), f"Modelando: {ESPECIES[especie][0]}…")
        bichos[especie] = criaturas.exportar(especie, carpeta / "art" / f"{especie}.glb", semilla=semilla + i, detalle=detalle)
    P(0.78, "Árboles y rocas…")
    for nombre_glb, partes in (("arbol_1", V.frondoso(semilla)), ("roca_1", V.penasco(semilla + 3))):
        V._asentar(partes)
        V.escribir(carpeta / "art" / "mundo" / f"{nombre_glb}.glb", partes)
    P(0.85, "Sintetizando los sonidos…")
    sfx = sonidos(carpeta / "sfx", semilla)
    (carpeta / "README.md").write_text(LEEME.format(titulo="La Raíz", nombre=nombre, godot=GP.GODOT_FEATURES,
                                                    armas="\n".join(f"- **{a['nombre']}**: {a['como']}" for a in ARMAS)), encoding="utf-8")
    return {"heroe": heroe, "criaturas": bichos, "sonidos": sfx, "nombre": nombre, "capitulos": len(datos["capitulos"])}


def _errores(texto: str) -> list[str]:
    return [l.strip() for l in texto.splitlines() if re.search(r"SCRIPT ERROR|Parse Error|^ERROR", l.strip())]


def verificar(carpeta: Path, *, progress=None, timeout: int = 900) -> dict:
    """Importa, juega la partida entera con el robot y repite sin munición (si igual «gana», la prueba no prueba nada)."""
    from ..game import godot

    P = progress or (lambda *_: None)
    carpeta = Path(carpeta)
    exe = godot.find()
    if not exe:
        return {"ok": None, "steps": {"godot": {"status": "omitido", "why": "No hay Godot en esta máquina: el proyecto está escrito pero no se ejecutó."}}}
    env = GP._engine_env()
    pasos: dict = {}
    P(0.1, "Importando en Godot…")
    r = GP._run([exe, "--headless", "--path", str(carpeta), "--import"], carpeta, timeout, env)
    errs = _errores(r["out"] + r["err"])
    pasos["importar"] = {"status": "pasó" if r["rc"] == 0 and not errs else "falló", "seconds": r["seconds"], "errors": errs[:12]}
    # importar no compila todo: unos cuadros de juego sí, y con un script roto Godot quedaría abierto sin hacer nada
    r = GP._run([exe, "--headless", "--path", str(carpeta), "--quit-after", "10"], carpeta, 120, env)
    errs = _errores(r["out"] + r["err"])
    pasos["arranca"] = {"status": "pasó" if r["rc"] == 0 and not errs else "falló", "seconds": r["seconds"], "errors": errs[:12]}
    if any(p["status"] != "pasó" for p in pasos.values()):
        return {"ok": False, "steps": pasos, "godot": godot.version(exe)}
    for paso, extra in (("robot", []), ("control_sin_municion", ["--sin-municion"])):
        P(0.3 if paso == "robot" else 0.75, "El robot juega la partida…" if paso == "robot" else "Control: sin balas no tiene que poder ganar…")
        guardado = f"user://robot_{paso}.json"
        intentos = []
        # la pregunta es si la partida SE PUEDE terminar: el robot tiene hasta tres vidas, y quedan anotadas todas
        for _ in range(3 if paso == "robot" else 1):
            r = GP._run([exe, "--headless", "--path", str(carpeta), "--", "--robot", f"--guardado={guardado}", *extra], carpeta, timeout, env)
            m = re.search(r"^ROBOT (\{.*\})", r["out"], re.M)
            inf = json.loads(m.group(1)) if m else None
            errs = _errores(r["out"] + r["err"])
            intentos.append(inf["resultado"] if inf else "sin informe")
            if paso == "robot":
                bien = bool(inf) and inf["resultado"] == "victoria" and inf["guardado"] and inf["bajas"] > 0 and not errs
            else:
                bien = bool(inf) and inf["resultado"] != "victoria" and inf["disparos"] == 0
            if bien or errs or not inf:
                break
        pasos[paso] = {"status": "pasó" if bien else "falló", "seconds": r["seconds"], "report": inf, "intentos": intentos, "errors": errs[:8],
                       "tail": "" if inf else (r["out"] + r["err"])[-800:]}
    return {"ok": all(p["status"] == "pasó" for p in pasos.values()), "steps": pasos, "godot": godot.version(exe)}


def capturar(carpeta: Path, destino: Path, *, timeout: int = 600) -> list[Path]:
    """Fotos del juego andando (necesita pantalla: en un servidor, xvfb)."""
    import os

    from ..game import godot

    exe = godot.find()
    if not exe:
        return []
    cmd = [exe, "--path", str(carpeta), "--resolution", "1280x720", "--fixed-fps", "60", "--", f"--captura={Path(destino).resolve()}"]
    if not os.environ.get("DISPLAY"):
        if not shutil.which("xvfb-run"):
            return []
        cmd = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24", *cmd]
    Path(destino).mkdir(parents=True, exist_ok=True)
    GP._run(cmd, carpeta, timeout, GP._engine_env())
    return sorted(Path(destino).glob("*.png"))


def pide_supervivencia(textos: list[str]) -> bool:
    return bool(re.search(PIDE, plano(" ".join(textos))))
