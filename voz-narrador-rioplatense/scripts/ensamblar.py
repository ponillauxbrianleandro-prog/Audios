#!/usr/bin/env python3
"""Une las frases ya convertidas, abriendo las pausas de datos/pausas.json donde hay un valle real.

En cada sitio de pausa busca, en la voz convertida, el punto de menor energía cerca de la
frontera entre palabras. Solo corta si ahí hay un valle de al menos MIN_PROFUNDIDAD dB bajo el
habla vecina. Si no lo hay: un sitio interno se salta (no se inventa una pausa en medio de un
sonido) y un borde entre frases se corta igual, con fundidos, porque ahí las dos frases se
convirtieron por separado. Todo queda registrado en el .sitios.json.

El silencio que se agrega sale de los propios tramos callados de la voz convertida, así que tiene
el mismo nivel y el mismo carácter que el resto.

Uso: python3 ensamblar.py plan.json carpeta_convertida pausas.json salida.wav
Salida: salida.wav (22,05 kHz) y salida.sitios.json con el detalle de cada costura.
"""
import argparse
import json
import random
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 22050
HOP = 0.0025
VENTANA = 0.010
BUSQUEDA = (0.12, 0.20)  # radios (s) alrededor de la frontera; el segundo se prueba si el primero no da valle
MIN_PROFUNDIDAD = 12.0  # dB entre el habla vecina y el valle
PENALIZACION = 6.0  # dB que "cuesta" alejarse todo el radio de búsqueda de la frontera
CONSERVAR = 0.05  # s de silencio real que se conserva a cada lado de un corte
FADE_SALIDA, FADE_ENTRADA = 0.020, 0.010
CRUCE = 0.020


# ------------------------------------------------------------------ energía y cortes
def energia_db(y):
    paso, ven = int(HOP * SR), int(VENTANA * SR)
    n = max((len(y) - ven) // paso, 1)
    r = np.array([np.sqrt(np.mean(y[i * paso:i * paso + ven] ** 2) + 1e-12) for i in range(n)])
    return 20 * np.log10(r)


def t_de(i):
    return i * HOP + VENTANA / 2


def i_de(t, n):
    return int(np.clip(round((t - VENTANA / 2) / HOP), 0, n - 1))


def buscar_corte(db, p):
    """Mejor punto de corte cerca de p (s). Devuelve (tiempo, profundidad_db)."""
    mejor = (p, 0.0)
    for radio in BUSQUEDA:
        a, b = i_de(p - radio, len(db)), i_de(p + radio, len(db))
        idx = np.arange(a, b + 1)
        costo = db[idx] + PENALIZACION * np.abs(t_de(idx) - p) / radio
        k = idx[np.argmin(costo)]
        local = db[i_de(p - 0.6, len(db)):i_de(p + 0.6, len(db)) + 1]
        profundidad = float(np.percentile(local, 90) - db[k])
        mejor = (t_de(k), profundidad)
        if profundidad >= MIN_PROFUNDIDAD:
            break
    return mejor


def region_callada(db, tc, umbral):
    """Extremos (te, ts) del tramo callado que contiene a tc."""
    k = i_de(tc, len(db))
    a = b = k
    while a > 0 and db[a - 1] <= umbral:
        a -= 1
    while b < len(db) - 1 and db[b + 1] <= umbral:
        b += 1
    return t_de(a), t_de(b)


# ------------------------------------------------------------------ silencio y uniones
def banco_de_silencio(frases_y, frases_db, piso):
    """Tramos callados (≥ 60 ms) de todas las frases convertidas."""
    trozos = []
    for y, db in zip(frases_y, frases_db):
        callado = db <= piso + 6
        i = 0
        while i < len(callado):
            if not callado[i]:
                i += 1
                continue
            j = i
            while j < len(callado) and callado[j]:
                j += 1
            if (j - i) * HOP >= 0.06:
                trozos.append(y[int(t_de(i) * SR):int(t_de(j - 1) * SR)])
            i = j
    return [t for t in trozos if len(t) >= int(0.06 * SR)]


def unir(a, b, xf):
    """Une a y b con cruce de potencia constante de xf muestras."""
    if len(a) == 0:
        return b.astype("float32")
    xf = min(xf, len(a), len(b))
    if xf <= 1:
        return np.concatenate([a, b]).astype("float32")
    fo = np.cos(np.linspace(0, np.pi / 2, xf)) ** 2
    fi = np.cos(np.linspace(np.pi / 2, 0, xf)) ** 2
    return np.concatenate([a[:-xf], a[-xf:] * fo + b[:xf] * fi, b[xf:]]).astype("float32")


def silencio(largo, banco, rng):
    """`largo` segundos de silencio hecho con tramos callados reales, cruzados para que no se note la unión."""
    n = int(largo * SR)
    if n <= 0:
        return np.zeros(0, dtype="float32")
    if not banco:
        return np.zeros(n, dtype="float32")
    out = np.zeros(0, dtype="float32")
    while len(out) < n:
        t = banco[rng.randrange(len(banco))]
        corto = min(len(t), int(0.30 * SR))
        ini = rng.randrange(0, len(t) - corto + 1)
        out = unir(out, t[ini:ini + corto].astype("float32"), int(0.03 * SR))
    return out[:n]


def fundido(x, largo, entrada):
    n = min(int(largo * SR), len(x))
    if n <= 1:
        return x
    x = x.copy()
    if entrada:
        x[:n] *= np.cos(np.linspace(np.pi / 2, 0, n)) ** 2
    else:
        x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    return x


# ------------------------------------------------------------------ ensamblado
def resolver_sitio(db, p, rol, piso):
    tc, prof = buscar_corte(db, p)
    ok = prof >= MIN_PROFUNDIDAD
    if ok:
        te, ts = region_callada(db, tc, max(float(db[i_de(tc, len(db))]) + 6.0, piso + 12.0))
        conserva = min(CONSERVAR, max(ts - te, 0.0) / 2)
        salida_y, entrada_y = te + conserva, ts - conserva
    else:
        te = ts = salida_y = entrada_y = tc
        conserva = 0.0
    estado = "ok" if ok else ("saltado" if rol == "interno" else "forzado")
    return {"tc": tc, "prof": prof, "salida_y": salida_y, "entrada_y": entrada_y, "conserva": conserva,
            "estado": estado}


def piezas_de_frase(f, y, db, fronteras, piso):
    """Devuelve (lista de piezas, sitios_saltados). Cada pieza: dict con y, kept_ini, kept_fin y sitios de borde."""
    escala = (len(y) / SR) / (f["t_audio_fin"] - f["t_audio_inicio"])
    pos = lambda idx: (fronteras[str(idx)] - f["t_audio_inicio"]) * escala  # noqa: E731

    nivel = np.percentile(db, 95)
    hablando = np.where(db > nivel - 35)[0]
    ini_borde = fin_borde = None
    if f["sitio_inicio"]:
        ini_borde = resolver_sitio(db, pos(f["sitio_inicio"]["idx"]), "inicio", piso)
        inicio = ini_borde["entrada_y"]
    else:
        inicio = max(t_de(hablando[0]) - 0.10, 0.0)
    if f["sitio_fin"]:
        fin_borde = resolver_sitio(db, pos(f["sitio_fin"]["idx"]), "fin", piso)
        fin = fin_borde["salida_y"]
    else:
        fin = min(t_de(hablando[-1]) + 0.30, len(y) / SR)

    internos, saltados = [], []
    for s in f["internos"]:
        r = resolver_sitio(db, pos(s["idx"]), "interno", piso)
        r.update(idx=s["idx"], tipo=s["tipo"])
        (internos if r["estado"] == "ok" else saltados).append(r)
    internos.sort(key=lambda r: r["tc"])

    limites = [(inicio, None)]
    for r in internos:
        limites += [(r["salida_y"], r), (r["entrada_y"], r)]
    limites.append((fin, None))
    piezas = []
    for m in range(0, len(limites), 2):
        (ini, r_ini), (fi, r_fin) = limites[m], limites[m + 1]
        seg = y[int(ini * SR):int(fi * SR)].copy()
        primera, ultima = m == 0, m == len(limites) - 2
        corte_ini = (r_ini is not None) or (primera and ini_borde is not None)
        corte_fin = (r_fin is not None) or (ultima and fin_borde is not None)
        if corte_ini:
            seg = fundido(seg, FADE_ENTRADA, True)
        if corte_fin:
            seg = fundido(seg, FADE_SALIDA, False)
        piezas.append({
            "y": seg,
            "kept_ini": (r_ini or (ini_borde if primera else None) or {"conserva": 0.0})["conserva"],
            "kept_fin": (r_fin or (fin_borde if ultima else None) or {"conserva": 0.0})["conserva"],
            "sitio_ini": r_ini if r_ini is not None else None,
        })
    return piezas, saltados, ini_borde, fin_borde


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("convertidas")
    ap.add_argument("pausas")
    ap.add_argument("salida")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    datos = json.loads(Path(a.pausas).read_text(encoding="utf-8"))
    fronteras = plan["fronteras"]
    tipo_de = {s["idx"]: s["tipo"] for s in datos["sitios"]}
    rng_dur = random.Random(datos["semilla"])
    objetivo = {s["idx"]: rng_dur.uniform(*datos["clases"][s["tipo"]]["segundos"])
                for s in sorted(datos["sitios"], key=lambda s: s["idx"])}

    frases = plan["frases"]
    ys, dbs = [], []
    for f in frases:
        y, sr = sf.read(str(Path(a.convertidas) / f["archivo"]), dtype="float32")
        assert sr == SR, f"{f['archivo']}: se esperaba {SR} Hz y es {sr} Hz"
        ys.append(y)
        dbs.append(energia_db(y))
    piso = float(np.percentile(np.concatenate(dbs), 5))
    banco = banco_de_silencio(ys, dbs, piso)
    print(f"piso de la voz convertida: {piso:.1f} dBFS | {len(banco)} tramos callados "
          f"({sum(len(t) for t in banco) / SR:.1f} s) para armar silencio")
    rng = random.Random(datos["semilla"] + 1)

    # secuencia global: pieza, pausa, pieza, pausa...
    secuencia, info_saltados = [], []
    for k, f in enumerate(frases):
        piezas, saltados, ini_borde, fin_borde = piezas_de_frase(f, ys[k], dbs[k], fronteras, piso)
        for q, p in enumerate(piezas):
            if q == 0 and f["sitio_inicio"]:
                p["pausa_previa"] = {"idx": f["sitio_inicio"]["idx"], "estado": ini_borde["estado"],
                                     "prof": ini_borde["prof"]}
            elif q > 0:
                r = p["sitio_ini"]
                p["pausa_previa"] = {"idx": r["idx"], "estado": "ok", "prof": r["prof"]}
            else:
                p["pausa_previa"] = None
            secuencia.append(p)
        info_saltados += [{"idx": r["idx"], "tipo": r["tipo"], "estado": "saltado",
                           "profundidad_db": round(r["prof"], 1), "pausa_s": 0.0} for r in saltados]

    salida = np.zeros(0, dtype="float32")
    sitios = list(info_saltados)
    previa = None
    for p in secuencia:
        pp = p["pausa_previa"]
        if pp is not None:
            d = objetivo[pp["idx"]]
            relleno = max(d - previa["kept_fin"] - p["kept_ini"], 0.05)
            ini_pausa = len(salida) / SR
            salida = unir(salida, silencio(relleno, banco, rng), int(CRUCE * SR))
            sitios.append({"idx": pp["idx"], "tipo": tipo_de[pp["idx"]], "estado": pp["estado"],
                           "profundidad_db": round(pp["prof"], 1), "pausa_s": round(d, 3),
                           "inicio_pausa_s": round(ini_pausa - previa["kept_fin"], 3)})
        salida = unir(salida, p["y"], int(CRUCE * SR))
        previa = p

    salida = fundido(salida, 0.10, False)
    sf.write(a.salida, salida, SR)
    sitios.sort(key=lambda s: s["idx"])
    Path(a.salida).with_suffix(".sitios.json").write_text(
        json.dumps({"duracion_s": round(len(salida) / SR, 2), "piso_dbfs": round(piso, 1), "sitios": sitios},
                   indent=1), encoding="utf-8")
    cuenta = {}
    for s in sitios:
        cuenta[s["estado"]] = cuenta.get(s["estado"], 0) + 1
    print(f"{a.salida}: {len(salida) / SR:.1f} s | sitios {cuenta} | "
          f"pausa total {sum(s['pausa_s'] for s in sitios):.1f} s")


if __name__ == "__main__":
    main()
