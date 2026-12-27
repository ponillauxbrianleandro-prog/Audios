"""Orquestador del Resultado 2 (pixel): lee las dos imágenes, viste a A con `vestir` (que NO abre archivos), mide y escribe la evidencia. Este módulo sí lee imágenes; el que pinta, no."""
from __future__ import annotations

import json

import numpy as np

from ..character.replica import seer
from . import descriptores as D
from .vestir import firma, novedad, proporciones, render, sellar, solo_recoloreado, vestir


def generar(ref_a, ref_b, salida, trabajo) -> dict:
    """Resultado 2 completo: viste a A, mide proporciones, novedad y estilo, repite sin la imagen y deja PNG + JSON en `salida`."""
    from pathlib import Path

    from PIL import Image
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(ref_a).convert("RGB")))
    o2 = seer.see(np.asarray(Image.open(ref_b).convert("RGB")))
    b, info = vestir(a)
    da, db, d2 = D.pixel(a), D.pixel(b), D.pixel(o2)
    nov = novedad(b, [a, o2])
    ctrl = novedad(solo_recoloreado(a), [a, o2])
    prop = proporciones(a, b)
    sello = sellar(a, ref_a, trabajo)
    k = 4
    ia, ib = render(a), render(b)
    ys, xs = np.nonzero(D._layer(b).idx >= 0)
    y0, y1 = max(0, ys.min() - 6), min(ia.shape[0], ys.max() + 8)
    big = lambda x: np.kron(x[y0:y1], np.ones((k, k, 1), np.uint8))                       # noqa: E731
    Image.fromarray(np.concatenate([big(ia), big(ib)], 1)).save(salida / "resultado2_comparacion.png")
    Image.fromarray(big(ib)).save(salida / "resultado2_personaje.png")
    doc = {"reglas_de_estilo_medidas_de_A": info["reglas"]["descriptores"], "piezas_nuevas_celdas": info["piezas"], "descriptores_resultado": db,
           "distancia_de_estilo_resultado_a_A": D.distancia(da, db), "distancia_de_estilo_resultado_a_soldado": D.distancia(d2, db), "distancia_de_estilo_A_a_soldado": D.distancia(da, d2),
           "proporciones": prop, "novedad": nov, "control_negativo_solo_recoloreado": {k: v for k, v in ctrl.items() if k.startswith("ok") or k == "iou_con_cada_original"},
           "descriptores_espaciales_reservados": {"R2": D.reservados(b), "A": D.reservados(a), "soldado": D.reservados(o2), "R2_vs_A": D.distancia_reservados(D.reservados(b), D.reservados(a)),
                                                  "A_vs_soldado": D.distancia_reservados(D.reservados(a), D.reservados(o2)), "R2_vs_soldado": D.distancia_reservados(D.reservados(b), D.reservados(o2))},
           "salto_de_luz_entre_vecinos": granulado(a, b),
           "sello_sin_la_imagen": sello, "bitmaps": 0, "firma": firma(b)}
    (salida / "resultado2.json").write_text(json.dumps(doc, indent=1, default=float))
    return doc


def granulado(a, b) -> dict:
    """Salto medio de luz entre celdas vecinas, por región del cuerpo, en las MISMAS celdas de A que conserva R2 (sin las piezas nuevas): mide cuánto más ruidoso es el dibujo."""
    La, Lb = D._layer(a), D._layer(b)
    laa, lab_b = D._hex_lab(a.palette), D._hex_lab(b.palette)
    n0 = len(a.part_names)
    out = {}
    for nm in ("head", "torso", "arm_l", "leg_l", "leg_r"):
        reg = (a.parts == a.part_names.index(nm)) & (La.idx >= 0) & (b.parts < n0) & (Lb.idx >= 0)

        def salto(L, lab):
            l = np.where(L.idx >= 0, lab[np.maximum(L.idx, 0), 0], np.nan)
            d = []
            for dy, dx in ((0, 1), (1, 0)):
                m = reg[:l.shape[0] - dy, :l.shape[1] - dx] & reg[dy:, dx:]
                v = np.abs(l[:l.shape[0] - dy, :l.shape[1] - dx] - l[dy:, dx:])[m]
                d += list(v[~np.isnan(v)])
            return float(np.mean(d))
        sa, sb = salto(La, laa), salto(Lb, lab_b)
        out[nm] = {"A": sa, "R2": sb, "cambio_pct": (sb / sa - 1) * 100}
    return out


# ------------------------------------------------------------------------------------------------------------------ para la app: cualquier personaje pixel de frente
REF_ANCLAS = {"top": 20, "neck": 79, "hip": 119, "ankle": 192, "cx": 53.7, "tw": 43}          # medidas en la vaquera, para la que está dibujado el armario


def anclas(seen) -> dict:
    """Alturas de cabeza/cuello/cadera/tobillo y ancho del torso de un personaje pixel con partes (celdas de su retícula)."""
    L = D._layer(seen)
    names = list(seen.part_names)
    m = L.idx >= 0

    def part(n):
        return (seen.parts == names.index(n)) & m
    h = part("head")
    t = part("torso")
    legs = part("leg_l") | part("leg_r")
    feet = part("foot_l") | part("foot_r")
    ty, tx = np.nonzero(t)
    ly = np.nonzero(legs)[0]
    fy = np.nonzero(feet)[0]
    return {"top": int(np.nonzero(h)[0].min()), "neck": int(np.nonzero(h)[0].max()), "hip": int(ly.min()), "ankle": int(fy.min() if len(fy) else ly.max()), "cx": float(tx.mean()), "tw": int(np.ptp(tx) + 1)}


def compatible(seen, tol: float = 0.12) -> dict:
    """¿El armario (casco, chaleco, mochila, fusil…) está dibujado para un cuerpo como este? Mide cuánto se aparta de la figura de referencia (relaciones, no tamaños) y dice qué no calza."""
    a = anclas(seen)
    h_ref, h = REF_ANCLAS["ankle"] - REF_ANCLAS["top"], a["ankle"] - a["top"]
    if h < 20:
        return {"ok": False, "motivo": "el personaje es demasiado chico", "anclas": a}
    esc = h / h_ref
    rel = {"cuello": (a["neck"] - a["top"]) / h / ((REF_ANCLAS["neck"] - REF_ANCLAS["top"]) / h_ref), "cadera": (a["hip"] - a["top"]) / h / ((REF_ANCLAS["hip"] - REF_ANCLAS["top"]) / h_ref),
           "ancho_torso": (a["tw"] / h) / (REF_ANCLAS["tw"] / h_ref)}
    mal = {k: round(v, 3) for k, v in rel.items() if abs(v - 1.0) > tol}
    return {"ok": bool(not mal and 0.97 <= esc <= 1.03), "motivo": None if (not mal and 0.97 <= esc <= 1.03) else ("proporciones distintas a las del armario: " + str(mal) if mal else f"el armario está dibujado a la escala de la vaquera (alto {h_ref} celdas); este personaje mide {h}"),
            "relaciones": rel, "escala": esc, "anclas": a}


def vestir_imagen(ref, salida, trabajo) -> dict:
    """Re-viste a UN personaje pixel (la imagen `ref`): la silueta nueva, el cuerpo, las medidas y el sello. No necesita una segunda imagen."""
    from pathlib import Path

    from PIL import Image
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(ref).convert("RGB")))
    from . import resultado2_filas as RF
    r, armadura = RF.vestir_con_armadura(ref, salida, trabajo, a)         # lo primero: la caballera (`armario_armadura`), dibujada sobre el cuerpo de la vaquera, con sus anclas medidas, sus compuertas y su sello
    if r is not None:
        return r
    c = compatible(a)
    if not c["ok"]:
        # el armario de la vaquera está dibujado para SU cuerpo: a otro se le prueba el armario por filas (hitos medidos de su propio cuerpo; `resultado2_filas`), con sus compuertas y su sello
        r = RF.vestir_imagen_filas(ref, salida, trabajo, a=a, ruta="el armario de la vaquera no le calza (" + str(c["motivo"]) + "); se probó el armario por filas")
        r["compatibilidad_con_el_armario_de_la_vaquera"] = c
        r["armadura"] = armadura
        return r
    b, info = vestir(a)
    nov = novedad(b, [a])
    ctrl = novedad(solo_recoloreado(a), [a])
    prop = proporciones(a, b)
    sello = sellar(a, ref, trabajo)
    gran = granulado(a, b)
    gran_ok = all(v["cambio_pct"] <= 15.0 for v in gran.values())
    k = 4
    ia, ib = render(a), render(b)
    ys, xs = np.nonzero(D._layer(b).idx >= 0)
    y0, y1 = max(0, ys.min() - 6), min(ia.shape[0], ys.max() + 8)
    big = lambda x: np.kron(x[y0:y1], np.ones((k, k, 1), np.uint8))                       # noqa: E731
    Image.fromarray(np.concatenate([big(ia), big(ib)], 1)).save(salida / "nuevo_comparacion.png")
    doc = {"hecho": True, "reglas_de_estilo_medidas": info["reglas"]["descriptores"], "piezas_celdas": info["piezas"], "proporciones": prop, "novedad": nov,
           "control_negativo_solo_recoloreado": {kk: v for kk, v in ctrl.items() if kk.startswith("ok")}, "sello_sin_la_imagen": sello, "bitmaps": 0, "compatibilidad": c,
           "salto_de_luz_entre_vecinos": gran, "granulado_ok": gran_ok, "ok": bool(prop["ok"] and nov["ok"] and sello["ok"] and gran_ok), "armadura": armadura}
    (salida / "nuevo_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


# ------------------------------------------------------------------------------------------------------------------ otro cuerpo: se lleva al armario y se trae de vuelta
def _mapa(a_ref: dict, a_obj: dict):
    """Correspondencia (y,x) de la retícula del armario → la del personaje: por tramos en y (cabeza, tronco, piernas, pies) y por escala del ancho del torso en x."""
    ys_r = [a_ref["top"], a_ref["neck"], a_ref["hip"], a_ref["ankle"]]
    ys_o = [a_obj["top"], a_obj["neck"], a_obj["hip"], a_obj["ankle"]]
    k = a_obj["tw"] / a_ref["tw"]

    def y_o(y):
        y = np.asarray(y, np.float64)
        pend = (ys_o[-1] - ys_o[-2]) / (ys_r[-1] - ys_r[-2])
        arr = np.interp(y, ys_r, ys_o)
        arr = np.where(y > ys_r[-1], ys_o[-1] + (y - ys_r[-1]) * pend, arr)
        return np.where(y < ys_r[0], ys_o[0] + (y - ys_r[0]) * (ys_o[1] - ys_o[0]) / (ys_r[1] - ys_r[0]), arr)

    def x_o(x):
        return a_obj["cx"] + (np.asarray(x, np.float64) - a_ref["cx"]) * k
    return y_o, x_o


def vestir_otro_cuerpo(seen, en_su_lugar: bool = False) -> tuple:
    """Viste a un personaje pixel de OTRO cuerpo con el mismo armario: el personaje se lleva (por tramos, vecino más cercano) a la retícula del armario, se viste ahí con `vestir` y el resultado se trae
    de vuelta a SU retícula. Lo fino del armario (diseñado a la escala de la vaquera) se pierde si el personaje es más chico: se mide en `perdida_de_detalle`. -> (Seen nuevo, informe)."""
    from . import vestir as V
    a = anclas(seen)
    y_o, x_o = _mapa(REF_ANCLAS, a)
    d = V.seen_a_dict(seen)
    idx0, parts0 = np.array(d["idx"], np.int16), np.array(d["parts"], np.int8)
    Ho, Wo = idx0.shape
    Hr, Wr = 220, 110                                    # retícula del armario (la de la vaquera, con margen)
    yy, xx = np.mgrid[0:Hr, 0:Wr]
    sy, sx = np.rint(y_o(yy) - 0.0).astype(int), np.rint(x_o(xx)).astype(int)
    ok = (sy >= 0) & (sy < Ho) & (sx >= 0) & (sx < Wo)
    wi, wp = np.full((Hr, Wr), -1, np.int16), np.full((Hr, Wr), -1, np.int8)
    wi[ok], wp[ok] = idx0[sy[ok], sx[ok]], parts0[sy[ok], sx[ok]]
    dw = dict(d, idx=wi.tolist(), parts=wp.tolist(), size=[Wr, Hr])
    aw = V.seen_de_dict(dw)
    bw, info = V.vestir(aw)
    Lw = D._layer(bw).idx
    # de vuelta: cada celda del personaje toma la celda del armario que le corresponde (inversa por búsqueda del vecino más cercano)
    gy, gx = np.mgrid[0:Ho + 40, 0:Wo + 20]
    ry = np.interp(gy, [y_o(0), y_o(Hr - 1)], [0, Hr - 1]) if False else None
    inv_y = np.zeros(Ho + 40)
    ys_r = np.arange(Hr)
    mapped = y_o(ys_r)
    for j in range(Ho + 40):
        inv_y[j] = ys_r[np.argmin(np.abs(mapped - (j - 20)))]
    k = a["tw"] / REF_ANCLAS["tw"]
    out = np.full((Ho, Wo), -1, np.int16)
    outp = np.full((Ho, Wo), -1, np.int8)
    pw = bw.parts
    for y in range(Ho):
        ry_ = int(inv_y[y + 20])
        for x in range(Wo):
            rx_ = int(round(REF_ANCLAS["cx"] + (x - a["cx"]) / k))
            if 0 <= rx_ < Wr:
                out[y, x] = Lw[ry_, rx_]
                outp[y, x] = pw[ry_, rx_]
    if en_su_lugar:
        return _en_su_lugar(seen, d, bw, Lw, pw, inv_y, a)
    dn = dict(V.seen_a_dict(bw), idx=out.tolist(), parts=outp.tolist(), size=list(seen.size))
    nuevo = V.seen_de_dict(dn)
    nuevo.palette = list(bw.palette)
    return nuevo, {"anclas": a, "escala_alto": (a["ankle"] - a["top"]) / (REF_ANCLAS["ankle"] - REF_ANCLAS["top"]), "escala_ancho": k, "celdas_antes": int((idx0 >= 0).sum()), "celdas_despues": int((out >= 0).sum()), "vestir": info}


def _en_su_lugar(seen, d, bw, Lw, pw, inv_y, a):
    """El CUERPO del personaje no se mueve ni una celda: cada celda del cuerpo conserva su parte; si la celda correspondiente del armario es equipo (casco, chaleco, rodilleras, bolsillo, cuello) toma su color
    (el mismo tono con otra luz), y lo que sobresale (mochila) se agrega afuera como piezas nuevas. Lo que el personaje ya trae (su arma) queda tal cual."""
    from . import vestir as V
    k = a["tw"] / REF_ANCLAS["tw"]
    idx0, parts0 = np.array(d["idx"], np.int16), np.array(d["parts"], np.int8)
    Ho, Wo = idx0.shape
    nombres_w = list(bw.part_names)
    gear_dentro = {nombres_w.index(g) for g in ("casco", "chaleco", "rodilleras", "bolsillo") if g in nombres_w}
    names0 = list(d["part_names"])
    propias = {names0.index(n) for n in ("arm_l", "arm_r", "hand_l", "hand_r") if n in names0}      # lo que sostiene su arma queda como estaba
    fuera = {nombres_w.index(g): g for g in ("mochila",) if g in nombres_w}
    names = list(d["part_names"])
    for g in list(fuera.values()) + [nombres_w[i] for i in sorted(gear_dentro)]:
        if g not in names:
            names.append(g)
    out, outp = idx0.copy(), parts0.copy()
    pal = list(bw.palette)
    pal_o = d["palette"]
    # la paleta del soldado y la nueva conviven: se mapea cada color del original a la nueva paleta
    mapa = {}
    for i, h in enumerate(pal_o):
        if h not in pal:
            pal.append(h)
        mapa[i] = pal.index(h)
    out = np.where(out >= 0, np.vectorize(lambda v: mapa.get(int(v), -1))(out), -1).astype(np.int16)
    # los oscuros casi neutros del original (el uniforme negro) toman el mismo tinte oliva que en `vestir`: misma luz, otro matiz
    from ..character.replica import seer as _seer
    lab = _seer.to_lab100(np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in pal], np.uint8).reshape(-1, 1, 3))[:, 0, :]
    for i in sorted(set(mapa.values())):
        if lab[i, 0] < 55 and np.hypot(lab[i, 1], lab[i, 2]) < 7.0:
            pal[i] = V._to_hex(np.array([[lab[i, 0], lab[i, 1] - 1.6, lab[i, 2] + 3.4]]))[0]
    cambiadas = 0
    for y in range(Ho):
        ry = int(inv_y[y + 20])
        for x in range(Wo):
            rx = int(round(REF_ANCLAS["cx"] + (x - a["cx"]) / k))
            if not (0 <= rx < Lw.shape[1]):
                continue
            pwv, cv = int(pw[ry, rx]), int(Lw[ry, rx])
            if cv < 0:
                continue
            if idx0[y, x] >= 0 and pwv in gear_dentro and int(parts0[y, x]) not in propias:
                out[y, x] = cv
                outp[y, x] = names.index(nombres_w[pwv])           # la celda es del equipo (casco, chaleco…) y se cuenta como cabeza/torso/pierna al medir proporciones
                cambiadas += 1
            elif idx0[y, x] < 0 and pwv in fuera:
                out[y, x] = cv
                outp[y, x] = names.index(fuera[pwv])
    out, outp, arma = _otra_arma(out, outp, parts0, names, pal)
    dn = dict(d, idx=out.tolist(), parts=outp.tolist(), palette=pal, part_names=names, size=list(seen.size))
    nuevo = V.seen_de_dict(dn)
    return nuevo, {"arma_nueva": arma, "anclas": a, "celdas_del_cuerpo_movidas": 0, "celdas_recoloreadas_con_equipo": cambiadas, "celdas_agregadas": int(((out >= 0) & (idx0 < 0)).sum()), "en_su_lugar": True}


def _otra_arma(out, outp, parts0, names, pal):
    """Cambia la FORMA del arma que sostiene el personaje: lo que sobresale del torso por el lado del arma (brazo + arma) se borra y se redibuja como una escopeta de corredera (cañón fino, guardamano
    y culata corta) con la misma extensión (mismas filas extremas y mismo borde izquierdo: el cuerpo mide igual). Lo que el arma vieja tapaba (el pecho) NO se inventa: son celdas del torso que ya tenían color.
    -> (idx, partes, informe)."""
    from . import vestir as V
    from ..character.replica import seer as _seer
    nm = lambda n: names.index(n) if n in names else -999                                      # noqa: E731
    tor = parts0 == nm("torso")
    ys_t, xs_t = np.nonzero(tor)
    if not len(xs_t):
        return out, outp, {"cambiada": False, "motivo": "no hay torso"}
    brazo = np.isin(parts0, [nm("arm_l"), nm("hand_l")]) & (out >= 0)
    x_t0 = int(xs_t.min())
    afuera = brazo & (np.arange(out.shape[1])[None, :] < x_t0 + 2)
    ys, xs = np.nonzero(afuera)
    if len(xs) < 20:
        return out, outp, {"cambiada": False, "motivo": "no hay arma que sobresalga"}
    lab = _seer.to_lab100(np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in pal], np.uint8).reshape(-1, 1, 3))[:, 0, :]
    usados = np.unique(out[afuera])
    orden = usados[np.argsort(lab[usados, 0])]
    oscuro, medio, claro = int(orden[0]), int(orden[len(orden) // 2]), int(orden[-1])
    x0, x1 = int(xs.min()), int(xs.max())
    yc = int(np.median(ys))
    pid_arm, pid_hand = nm("arm_l"), nm("hand_l")
    old = afuera.copy()
    out[old] = -1
    outp[old] = -1
    def poner(y, xa, xb, c, pid):
        for x in range(xa, xb + 1):
            out[y, x] = c
            outp[y, x] = pid
    poner(yc - 1, x0, x1 - 6, medio, pid_hand)                  # cañón
    poner(yc, x0, x1, oscuro, pid_hand)
    poner(yc + 1, x0 + 1, x1 - 5, oscuro, pid_hand)
    poner(yc + 1, x0 + (x1 - x0) // 3, x0 + (x1 - x0) // 3 + 3, claro, pid_arm)      # guardamano de corredera
    poner(yc + 2, x0 + (x1 - x0) // 3, x0 + (x1 - x0) // 3 + 3, medio, pid_arm)
    poner(yc - 1, x1 - 5, x1, oscuro, pid_arm)                  # caja de la recámara y culata corta
    poner(yc + 2, x1 - 5, x1, medio, pid_arm)
    return out, outp, {"cambiada": True, "celdas_borradas": int(old.sum()), "tipo": "escopeta de corredera", "extension_x": [x0, x1], "fila_central": yc}
