"""Reconstrucción 3D de un dibujo realista sobre el cuerpo anatómico: ajusta la pose a lo observado, arma la escena en Blender y la renderiza.

El render NO abre la imagen de referencia: usa la geometría, los colores y las luces de `escena.json`. Lo oculto (espalda, lado lejano) es inferido."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import numpy as np

from . import anatomia as A
from . import blender

SCRIPT = Path(__file__).resolve().parent / "escena_realista.bpy"
DEDOS_GRADOS = (38.0, 55.0, 40.0)                 # flexión de cada falange al sostener algo


def camara(a: dict, escena: dict) -> dict:
    """Cámara del dibujo: la coronilla observada queda en su píxel a la escala pedida."""
    W, H = escena["size"]
    f, px = escena["camara"]["f"], escena["camara"]["px_por_dm"]
    body = np.unique(a["f_body"])
    top = float(a["V"][body, 1].max())
    cx, cy = escena["puntos"]["coronilla"][:2]
    return {"f": f, "dist": f / px, "size": [W, H], "x": (W / 2 - cx) / px, "y": top - (H / 2 - cy) / px}


def cerrar_manos(a: dict, pose: dict) -> dict:
    """Flexiona los dedos hacia la palma (el eje sale de la geometría de cada mano)."""
    out = dict(pose)
    for lado in ("L", "R"):
        h = lambda n: a["head"][a["index"][n + "." + lado]].astype(float)          # noqa: E731
        palma = np.cross(h("finger2-1") - h("wrist"), h("finger5-1") - h("wrist"))
        palma /= np.linalg.norm(palma)
        if palma[1] > 0:                                                          # en reposo la palma mira hacia abajo/adentro
            palma = -palma
        for dedo in (2, 3, 4, 5):
            for seg, grados in enumerate(DEDOS_GRADOS, 1):
                nombre = f"finger{dedo}-{seg}.{lado}"
                i = a["index"][nombre]
                d = a["tail"][i] - a["head"][i]
                eje = np.cross(d / np.linalg.norm(d), palma)
                eje /= np.linalg.norm(eje) or 1.0
                out[nombre] = (eje * np.radians(grados * (1.0 + 0.08 * (dedo - 2)))).tolist()
    return out


def normales(V: np.ndarray, faces: np.ndarray) -> np.ndarray:
    n = np.zeros_like(V)
    for tri in ((0, 1, 2), (0, 2, 3)):
        p0, p1, p2 = V[faces[:, tri[0]]], V[faces[:, tri[1]]], V[faces[:, tri[2]]]
        c = np.cross(p1 - p0, p2 - p0)
        for k in tri:
            np.add.at(n, faces[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def _partes(a: dict) -> np.ndarray:
    """0 torso/piernas · 1 brazos · 2 manos · 3 cabeza y cuello (por el hueso de mayor peso)."""
    def cual(b):
        if b.startswith(("wrist", "finger", "metacarpal")):
            return 2
        if b.startswith(("upperarm", "lowerarm")):
            return 1
        if b.startswith(("head", "neck", "jaw", "eye", "orbicularis", "oris", "levator", "temporalis", "risorius", "special", "tongue", "oculi")):
            return 3
        return 0
    por_hueso = np.array([cual(b) for b in a["bones"]], np.int8)
    return por_hueso[a["bi"][:, 0]]


def preparar(escena: dict, *, ajuste: dict | None = None, pose_extra: dict | None = None) -> tuple:
    """-> (arreglos para Blender, escena con `camara_mundo`, informe del ajuste)."""
    a = A.cargar()
    cam = camara(a, escena)
    if ajuste is None:
        ajuste = A.ajustar(a, escena["puntos"], cam, yaw0=escena["giro_inicial_rad"], inicial=escena["pose_inicial"], manos_juntas=bool(escena.get("manos_juntas")))
    parpados = A.bordes_de_parpado(a)                        # se eligen en la anatomía sin graduar: los índices no cambian
    a = A.morfar(a, escena.get("rasgos"))
    pose = cerrar_manos(a, ajuste["pose"])
    for k, v in {**(escena.get("expresion") or {}), **(pose_extra or {})}.items():
        pose[k] = (np.asarray(pose.get(k, (0, 0, 0)), float) + np.asarray(v, float)).tolist()
    M = A.matrices(a, pose, ajuste["root"], ajuste["root_t"])
    V = A.deformar(a, M)
    R = a["V"].astype(float)
    body = a["f_body"]
    hi = a["index"]["head"]
    ojos, radios = {}, []
    for lado, key in (("l", "eye.L"), ("r", "eye.R")):
        ids = np.unique(a["f_eye_" + lado])
        centro = R[ids].mean(0)
        radios.append(np.linalg.norm(R[ids] - centro, axis=1).mean())
        ojos[lado] = (centro, M[hi][:, :3] @ centro + M[hi][:, 3])
    bocas = np.unique(body)
    ojo_y = (ojos["l"][0][1] + ojos["r"][0][1]) / 2
    labios = bocas[(np.abs(R[bocas, 0]) < 0.04) & (R[bocas, 1] > ojo_y - 0.66) & (R[bocas, 1] < ojo_y - 0.46)]
    boca = R[labios[np.argmax(R[labios, 2])]]
    p = lambda n: A.punta(a, M, n)                                                # noqa: E731
    datos = {"V": V, "rest": R, "N": normales(V, body), "parte": _partes(a), "cabeza_mat": M[hi], "boca_rest": boca,
             "eye_l_rest": ojos["l"][0], "eye_r_rest": ojos["r"][0], "eye_l_pos": ojos["l"][1], "eye_r_pos": ojos["r"][1], "eye_radio": np.float64(np.mean(radios) * 0.97),
             "cintura_y": np.float64(a["head"][a["index"]["spine05"]][1] + 0.6), "cadera_z": np.float64((p("upperleg01.L")[2] + p("upperleg01.R")[2]) / 2),
             "pecho_z": np.float64(p("spine01")[2]), "mano_z": np.float64((p("finger3-1.L")[2] + p("finger3-1.R")[2]) / 2)}
    for lado, l in (("L", "l"), ("R", "r")):
        datos[f"muneca_{l}"], datos[f"codo_{l}"] = p(f"wrist.{lado}"), p(f"lowerarm01.{lado}")
    for k, ids in parpados.items():
        datos["parpado_" + k] = V[ids]
    datos["cuello_y"] = np.float64(a["head"][a["index"]["neck01"]][1])
    for k in ("body", "eye_l", "eye_r", "lash_l", "lash_r", "teeth_up", "teeth_lo"):
        datos["f_" + k] = a["f_" + k]
    s = copy.deepcopy(escena)
    s["camara_mundo"] = cam
    return datos, s, ajuste


def graduar(img, grado: dict | None):
    """Revelado final (aprendido de la referencia): negro, ganancia y gamma por canal y viñeta. Neutro si no hay."""
    from PIL import Image
    if not grado:
        return img
    x = np.asarray(img.convert("RGB"), np.float32) / 255.0
    for c in range(3):
        v = np.clip(x[..., c] * grado.get("ganancia", (1, 1, 1))[c] + grado.get("negro", (0, 0, 0))[c], 0.0, 1.0)
        x[..., c] = v ** (1.0 / grado.get("gamma", (1, 1, 1))[c])
    h, w = x.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = (((xx + 0.5) / w - 0.5) ** 2 + ((yy + 0.5) / h - 0.5) ** 2) * 2.0
    x *= np.clip(1.0 - grado.get("vineta", 0.0) * r2, 0.0, 1.0)[..., None]
    return Image.fromarray(np.clip(x * 255.0 + 0.5, 0, 255).astype(np.uint8))


def renderizar(datos: dict, escena: dict, salida, *, exe: str | None = None, timeout: int = 1800, revelar: bool = True) -> Path:
    salida = Path(salida).resolve()
    salida.parent.mkdir(parents=True, exist_ok=True)
    exe = exe or blender.find()
    if not exe:
        raise RuntimeError("no encontré Blender: esta reconstrucción corre en la PC (poné KERNEL_BLENDER con la ruta)")
    npz, js = salida.with_suffix(".npz"), salida.with_suffix(".escena.json")
    np.savez(npz, **datos)
    js.write_text(json.dumps(escena, ensure_ascii=False), encoding="utf-8")
    try:
        r = subprocess.run([str(exe), "-b", "--factory-startup", "-P", str(SCRIPT), "--", str(npz), str(js), str(salida)], capture_output=True, text=True, timeout=timeout)
        if r.returncode or not Path(escena.get("guardar_glb") if escena.get("sin_render") else salida).exists():
            raise RuntimeError("Blender no produjo el render:\n" + "\n".join((r.stdout + r.stderr).splitlines()[-30:]))
    finally:
        npz.unlink(missing_ok=True)
        js.unlink(missing_ok=True)
    if revelar and escena.get("grado"):
        from PIL import Image
        with Image.open(salida) as im:
            out = graduar(im, escena["grado"])
        out.save(salida)
    return salida
