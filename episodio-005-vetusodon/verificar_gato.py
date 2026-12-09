#!/usr/bin/env python3
"""Compuertas del GATO y de su ANIMACIÓN (ronda 4). Las llama `verificar.py gato` / `verificar.py animacion` (corren con el Python de .venv_render).

gato        1 paleta        ≥ 90 % de los píxeles del gato (sin brillos blancos) a ΔE OKLab ≤ 0,06 de la paleta MEDIDA del dibujo del autor y de la tapa del libro (k-means)
            2 pelaje        crema en panza (tercio inferior del tronco) ≥ 30 %, en el lomo ≤ 15 %, y 0 % en la parte baja de las patas (sin pelo)
            3 pata de oso   6 lóbulos en el contorno del parche dorado y el «3» con correlación ≥ 0,70 contra el «3» del dibujo del autor
            4 libro en reposo   «pan»: solidez del tronco (área / casco convexo, sin cola) ≥ 0,85 y proporción ancho/alto entre 1,5 y 2,6
            5 estilos       los 6 estilos cumplen 1 y 3 (misma paleta y mismo «3»)
animacion   sin audio · con alfa · primer/último cuadro vacíos · duración 14–18 s · primer aterrizaje con las patas en el borde superior del botón (±6 px, dentro de su ancho) ·
            mirada ≥ 1 s con la cabeza ≥ 20° hacia abajo · el pelito se suelta con las 4 patas en el aire, entra en la caja de la campana y ésta se activa DESPUÉS ·
            aterriza con las 4 patas en el suelo (±6 px) · la dirección se invierte · ≥ 3 ladridos con la boca abierta y el texto · sale de cuadro
Todo se mide sobre los píxeles de los cuadros renderizados (el gato se dibuja aparte para poder aislar sus píxeles) y sobre el JSON de eventos que escribe gag_gato.py.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

EP = Path(__file__).resolve().parent
sys.path.insert(0, str(EP / "render"))
sys.path.insert(0, str(EP / "render" / "personajes"))
import gato_peludo as G  # noqa: E402

ESTILOS = ["peluche", "realista", "toon3d", "hamster_triste", "shiba_reojo", "capibara_zen"]


# ------------------------------------------------------------------------------------------ color
def oklab(rgb):
    c = np.asarray(rgb, np.float64).reshape(-1, 3) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = 0.4122214708 * c[:, 0] + 0.5363325363 * c[:, 1] + 0.0514459929 * c[:, 2]
    m = 0.2119034982 * c[:, 0] + 0.6806995451 * c[:, 1] + 0.1073969566 * c[:, 2]
    s = 0.0883024619 * c[:, 0] + 0.2817188376 * c[:, 1] + 0.6299787005 * c[:, 2]
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_, 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_, 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_], axis=1)


def kmeans_paleta(rgb, k, semilla=3):
    import cv2
    z = rgb.reshape(-1, 3).astype(np.float32)
    if len(z) > 60000:
        z = z[np.random.RandomState(semilla).choice(len(z), 60000, replace=False)]
    cv2.setRNGSeed(semilla)
    _, _, cen = cv2.kmeans(z, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    return cen


def paleta_referencia():
    """Colores MEDIDOS (no los de PAL): k-means del dibujo del autor (busto vectorizado) y de la textura de la tapa del libro."""
    from PIL import Image
    b = np.array(Image.open(EP / "assets" / "gato" / "busto_frontal.png").convert("RGBA"))
    px = b[b[..., 3] > 200][:, :3]
    ref = [kmeans_paleta(px, 10)]
    tex = EP / "assets" / "mascota3d" / "tex" / "portada_color.jpg"
    if tex.exists():
        t = np.array(Image.open(tex).convert("RGB"))
        ref.append(kmeans_paleta(t, 6))
    return np.concatenate(ref, axis=0)


def fraccion_paleta(img_rgba, ref_lab, umbral=0.06):
    a = img_rgba[..., 3] > 200
    px = img_rgba[a][:, :3].astype(np.float64)
    blanco = (px.min(axis=1) > 235)                                 # brillos de los ojos y dientes: se descuentan (< 1 % del gato)
    px = px[~blanco]
    lab = oklab(px)
    d = np.sqrt(((lab[:, None, :] - ref_lab[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
    return float((d <= umbral).mean()), int(len(px))


# ------------------------------------------------------------------------------------------ partes
def render(g, pose, vista="perfil", pan=False, direccion=1, w=900, h=760, ancla=None):
    return g.dibujar(pose, w, h, ancla or (w / 2, h - 80), direccion=direccion, vista=vista, pan=pan)


def mascara_color(img, color, tol=40):
    d = np.abs(img[..., :3].astype(int) - np.array(color)).sum(axis=2)
    return (d < tol) & (img[..., 3] > 200)


def lobulos(mask):
    """Cuenta las almohadillas del contorno exterior de la silueta del parche: valles profundos del casco convexo (profundidad ≥ 4 % del diámetro) en la MITAD SUPERIOR
    (donde está el arco de dedos) + 1. Seis almohadillas en arco → 5 valles."""
    import cv2
    m = (mask.astype(np.uint8) * 255)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return 0
    c = max(cnts, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(c)
    diam = max(w, h)
    cy = y + h * 0.5
    hull = cv2.convexHull(c, returnPoints=False)
    defs = cv2.convexityDefects(c, hull)
    if defs is None:
        return 1
    n = 0
    for s_, e_, f_, d_ in defs.reshape(-1, 4):
        if d_ / 256.0 >= 0.04 * diam and c[f_][0][1] < cy:
            n += 1
    return n + 1


def tres_correlacion(img_parche):
    """Correlación (Pearson sobre máscaras suavizadas 96×96) entre el «3» tinta del parche y el «3» del dibujo del autor."""
    import cv2
    from PIL import Image
    b = np.array(Image.open(EP / "assets" / "gato" / "busto_frontal.png").convert("RGBA"))
    h, w = b.shape[:2]
    d = np.abs(b[..., :3].astype(int) - np.array(G.PAL["tinta"])).sum(axis=2)
    m = (d < 22) & (b[..., 3] > 200)
    m[:760, :] = False
    m[:, :260] = False
    m[:, 1040:] = False
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    x, y, ww, hh, _ = st[i]
    aut = (lab == i)[y:y + hh, x:x + ww]
    mi = mascara_color(img_parche, G.PAL["tinta"], tol=30)
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(mi.astype(np.uint8), connectivity=8)
    if n2 < 2:
        return 0.0
    j = 1 + int(np.argmax(st2[1:, cv2.CC_STAT_AREA]))
    x2, y2, w2, h2, _ = st2[j]
    mio = (lab2 == j)[y2:y2 + h2, x2:x2 + w2]

    def norm(a):
        r = cv2.resize(a.astype(np.float32), (96, 96), interpolation=cv2.INTER_AREA)
        return cv2.GaussianBlur(r, (0, 0), 2.0)
    A, B = norm(aut), norm(mio)
    return float(np.corrcoef(A.ravel(), B.ravel())[0, 1])


def parche_solo(estilo, tam=420):
    import skia
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(tam * 2, tam * 2, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.Color(0, 0, 0, 0))
    G.parche_pata(c, tam, tam, tam * 1.1, estilo, semilla=5)
    return G.desmultiplicar(np.frombuffer(surf.makeImageSnapshot().tobytes(), np.uint8).reshape(tam * 2, tam * 2, 4))


# ------------------------------------------------------------------------------------------ gato
def medir_gato():
    ref = paleta_referencia()
    ref_lab = oklab(ref)
    v = dict()
    por_estilo = {}
    for e in ESTILOS:
        g = G.Gato(e, px=420)
        vistas = [render(g, dict(cabeza=dict(yaw=0.55))), render(g, dict(cabeza=dict(yaw=0.0)), vista="frente"), render(g, dict(cabeza=dict(yaw=0.45)), pan=True)]
        fr = [fraccion_paleta(im, ref_lab)[0] for im in vistas]
        pat = parche_solo(e)
        lob = lobulos(pat[..., 3] > 200)
        cor = tres_correlacion(pat)
        por_estilo[e] = dict(paleta_perfil=round(fr[0], 3), paleta_frente=round(fr[1], 3), paleta_pan=round(fr[2], 3), lobulos=lob, tres_corr=round(cor, 3))
    v["paleta_min"] = min(min(d["paleta_perfil"], d["paleta_frente"], d["paleta_pan"]) for d in por_estilo.values())
    v["paleta_realista"] = por_estilo["realista"]["paleta_perfil"]
    v["paleta_peluche"] = por_estilo["peluche"]["paleta_perfil"]
    # pelaje (estilo peluche y realista, perfil de pie, sin cola)
    for e in ("peluche", "realista"):
        g = G.Gato(e, px=420)
        pose = dict(cabeza=dict(yaw=0.55), cola=dict(largo=0.0005, grosor=0.01))
        im = render(g, pose, w=900, h=760, ancla=(450, 680))
        a = im[..., 3] > 200
        ys, xs = np.where(a)
        crema = mascara_color(im, G.PAL["crema"], tol=40) | mascara_color(im, G.PAL["crema_osc"], tol=40)
        y_suelo = 680
        alt = 0.50 * 420
        # tronco: entre (alt-0.31) y (alt+0.31) sobre el suelo y x del cuerpo (−0.5..+0.35)
        x0, x1 = int(450 - 0.5 * 420), int(450 + 0.35 * 420)
        t_top, t_bot = int(y_suelo - (alt + 0.31 * 420)), int(y_suelo - (alt - 0.31 * 420))
        alto_t = t_bot - t_top
        panza = (slice(t_top + int(alto_t * 0.62), t_bot), slice(x0, x1))
        lomo = (slice(t_top, t_top + int(alto_t * 0.30)), slice(x0, x1))
        patas = (slice(int(y_suelo - 0.085 * 420), y_suelo - 2), slice(x0 - 40, x1 + 60))
        f = lambda reg: float(crema[reg].sum() / max(1, a[reg].sum()))
        v[f"crema_panza_{e}"] = round(f(panza), 3)
        v[f"crema_lomo_{e}"] = round(f(lomo), 3)
        v[f"crema_patas_{e}"] = round(f(patas), 3)
    # libro en reposo: «pan» sin cola, sin cabeza girada (mide el tronco)
    g = G.Gato("peluche", px=420)
    pose = dict(cabeza=dict(yaw=0.45, dx=4.0), cola=dict(largo=0.0005, grosor=0.01))      # sin cabeza (fuera de cuadro) y sin cola: se mide el tronco
    im = render(g, pose, pan=True, w=900, h=760, ancla=(450, 700))
    import cv2
    a = (im[..., 3] > 200).astype(np.uint8)
    cnts, _ = cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea)
    hull = cv2.convexHull(c)
    tr = a.copy()
    cnts2, _ = cv2.findContours(tr, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c2 = max(cnts2, key=cv2.contourArea)
    v["pan_solidez_tronco"] = round(float(cv2.contourArea(c2) / cv2.contourArea(cv2.convexHull(c2))), 3)
    x, y, w, h = cv2.boundingRect(c2)
    v["pan_proporcion_ancho_alto"] = round(w / h, 2)
    v["pan_solidez_total"] = round(float(cv2.contourArea(c) / cv2.contourArea(hull)), 3)
    # estilos
    v["lobulos_min"] = min(d["lobulos"] for d in por_estilo.values())
    v["lobulos_max"] = max(d["lobulos"] for d in por_estilo.values())
    v["tres_corr_min"] = min(d["tres_corr"] for d in por_estilo.values())
    v["tres_corr_peluche"] = por_estilo["peluche"]["tres_corr"]
    v["estilos_ok"] = sum(1 for d in por_estilo.values() if d["lobulos"] == 6 and d["tres_corr"] >= 0.70 and min(d["paleta_perfil"], d["paleta_frente"], d["paleta_pan"]) >= 0.90)
    v["_por_estilo"] = por_estilo
    return v


# ------------------------------------------------------------------------------------------ animación
def ffprobe(ruta, *campos):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", ",".join(campos), "-of", "json", str(ruta)], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def medir_animacion(base=None):
    base = Path(base or EP / "assets" / "gato" / "animaciones" / "gag_gato")
    web, prev, ev_f = Path(str(base) + ".webm"), Path(str(base) + "_prev.mp4"), Path(str(base) + "_eventos.json")
    ev = json.loads(ev_f.read_text())
    cu = ev["cuadros"]
    fps = ev["fps"]
    v = {}
    # --- flujo de video
    pw = ffprobe(web, "stream=codec_type,codec_name,duration")
    pp = ffprobe(prev, "stream=codec_type,codec_name,duration")
    tipos = [s["codec_type"] for s in pw.get("streams", [])] + [s["codec_type"] for s in pp.get("streams", [])]
    v["flujos_de_audio"] = tipos.count("audio")
    dur = float(pp["streams"][0].get("duration") or 0)
    v["duracion_s"] = round(dur, 2)
    # --- alfa real del WebM (se decodifica con libvpx-vp9, que conserva el canal alfa)
    def cuadro_webm(t):
        r = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-ss", str(t), "-i", str(web), "-frames:v", "1", "-pix_fmt", "rgba", "-f", "rawvideo", "-"], capture_output=True)
        return np.frombuffer(r.stdout, np.uint8).reshape(ev["H"], ev["W"], 4)
    c0, c_fin, c_med = cuadro_webm(0.0), cuadro_webm(dur - 1.0 / fps - 0.001), cuadro_webm(12.0)
    v["alfa_med_pct_transparente"] = round(float((c_med[..., 3] == 0).mean() * 100), 1)
    v["alfa_max_primer_cuadro"] = int(c0[..., 3].max())
    v["alfa_max_ultimo_cuadro"] = int(c_fin[..., 3].max())
    ymins = [c["bbox"][1] for c in cu if "bbox" in c]
    v["gato_ymin_min_px"] = int(min(ymins)) if ymins else -1
    # --- eventos
    t = np.array([c["t"] for c in cu])
    fase = [c["fase"] for c in cu]
    btn = ev["btn"]
    top = ev["btn_top"]
    suelo = ev["ground"]
    # primer aterrizaje: primer cuadro de «analiza»
    i_an = next(i for i, f in enumerate(fase) if f == "analiza")
    c = cu[i_an]
    # el pie más bajo (ymax del recorte del gato) se compara con la cara superior del botón (el ancla baja 4 px por el grosor del pie); se toma el mínimo de 3 cuadros por el aplastamiento
    ym = [cu[i]["ymax"] for i in range(i_an, i_an + 3) if "ymax" in cu[i]]
    v["aterrizaje1_error_px"] = round(float(np.min(np.abs(np.array(ym) - top))), 1)
    v["aterrizaje1_x_en_boton"] = bool(btn[0] + 60 < c["x"] < btn[2] - 60)
    # mirada: tramo continuo con cab_pitch ≥ 20
    mejor, cur, t0 = 0.0, 0.0, None
    for i, ci in enumerate(cu):
        if ci["fase"] == "analiza" and ci["cab_pitch"] >= 20:
            cur = (ci["t"] - t0) + 1.0 / fps if t0 is not None else 1.0 / fps
            t0 = t0 if t0 is not None else ci["t"]
            mejor = max(mejor, cur)
        else:
            t0 = None
    v["mirada_abajo_s"] = round(mejor, 2)
    v["mirada_cabeza_pitch_max"] = max(ci["cab_pitch"] for ci in cu if ci["fase"] == "analiza")
    # pelito: primer cuadro con pelo
    i_pelo = next(i for i, ci in enumerate(cu) if ci["pelo"] is not None)
    v["pelo_suelta_con_4_patas_en_el_aire"] = bool(cu[i_pelo]["vuelo"] and cu[i_pelo]["fase"] == "salto2")
    bx, by = ev["bell"]
    caja = (bx - 85, by - 190 + 20, bx + 85, by - 190 + 200)           # cuerpo de la campana (la imagen de 260 px se pega en (bx−130, by−190))
    i_entra = next((i for i, ci in enumerate(cu) if ci["pelo"] is not None and caja[0] <= ci["pelo"][0] <= caja[2] and caja[1] - 10 <= ci["pelo"][1] <= caja[3]), None)
    i_act = next((i for i, ci in enumerate(cu) if ci["campana_act"]), None)
    v["pelo_entra_en_campana"] = i_entra is not None
    v["campana_activa_despues_del_pelo"] = bool(i_entra is not None and i_act is not None and i_act >= i_entra and i_act - i_entra <= 3 and cu[i_act - 1]["campana_act"] is False)
    # aterriza: primer cuadro de «aterriza»
    i_at = next(i for i, f in enumerate(fase) if f == "aterriza")
    ym2 = [cu[i]["ymax"] for i in range(i_at, i_at + 3) if "ymax" in cu[i]]
    v["aterrizaje2_error_px"] = round(float(np.min(np.abs(np.array(ym2) - suelo))), 1)
    v["aterrizaje2_con_4_patas"] = bool(not cu[i_at]["vuelo"])
    # dirección: giro negativo antes de la vuelta, positivo después
    g_antes = [ci["giro"] for ci in cu if ci["fase"] in ("salto2", "aterriza")]
    g_desp = [ci["giro"] for ci in cu if ci["fase"] == "ladra"]
    v["direccion_se_invierte"] = bool(g_antes and g_desp and np.mean(np.sign(g_antes)) < 0 and np.mean(np.sign(g_desp)) > 0)
    # ladridos: episodios contiguos con boca ≥ 0,6 y texto
    n, activo = 0, False
    for ci in cu:
        ok = ci["boca"] >= 0.6 and ci["guau"]
        if ok and not activo:
            n += 1
        activo = ok
    v["ladridos"] = n
    # sale de cuadro: últimos cuadros con el gato fuera
    ult = [ci for ci in cu if ci["fase"] == "se_va"]
    v["sale_de_cuadro"] = bool(ult and ("bbox" not in ult[-1] or ult[-1]["bbox"][2] < 5 or ult[-1]["x"] < -250))
    # entra caminando: el primer cuadro con el gato visible NO está a mitad de pantalla
    prim = next(ci for ci in cu if "bbox" in ci)
    v["entra_por_el_borde"] = bool(prim["bbox"][0] >= ev["W"] - 400)
    # --- bucle de INICIO (si existe): sin audio, con alfa, 24 fps y empalme sin salto
    ini = Path(str(base).replace("gag_gato", "inicio_gato") + ".webm")
    if ini.exists():
        pi = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,r_frame_rate:format=duration", "-of", "json", str(ini)], capture_output=True, text=True).stdout)
        v["inicio_flujos_de_audio"] = [s["codec_type"] for s in pi["streams"]].count("audio")
        v["inicio_duracion_s"] = round(float(pi["format"]["duration"]), 2)
        rr = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(ini), "-pix_fmt", "rgba", "-f", "rawvideo", "-"], capture_output=True)
        fr = np.frombuffer(rr.stdout, np.uint8).reshape(-1, ev["H"], ev["W"], 4)
        dif = [float(np.abs(fr[i + 1].astype(int) - fr[i].astype(int)).mean()) for i in range(len(fr) - 1)]
        costura = float(np.abs(fr[0].astype(int) - fr[-1].astype(int)).mean())
        v["inicio_costura_sobre_max_paso"] = round(costura / max(max(dif), 1e-6), 2)
        v["inicio_transparente_pct"] = round(float((fr[0][..., 3] == 0).mean() * 100), 1)
    return v


METAS_EXTRA = {}
