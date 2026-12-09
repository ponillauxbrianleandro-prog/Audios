#!/usr/bin/env python3
"""Arma la narración v7 (ronda 4) a partir del informe del selector: un .wav por línea, las duraciones y las métricas.

  voice_ai/.venv_eval/bin/python voice_ai/ronda4/armar_v7.py --mont voice_ai/ronda4/mont_v7p --informe voice_ai/ronda4/narracion_completa_informe.json \
        --salida voice_ai/narracion_v7 [--lineas 01_0,01_1,...]

Para cada línea: toma elegida (`por_linea[id].elegida`, ya montada con PSOLA + grosor) → recorte de silencios de los extremos (umbral −42 dB, margen 30 ms) →
nivel de habla acercado al de la mediana de las líneas SIN marca de nivel (±4 dB; `aparte` −3 dB y `ternura` −2 dB conservan su diferencia) → limitador −1,5 dBTP.
Salida (mismo formato que la v6, para que `tiempos_v4`, `mezcla_v13` y `verificar_entrega_v3` la lean sin cambios de estructura):
  narracion_v7/linea/<id>.wav   24 kHz, float32, mono
  narracion_v7/durs_v7.json     {id: segundos}
  narracion_v7/metricas.json    {id: {elegida, similitud, wer, arousal, sps, caida_final_st, cortes_min, palabras, dnsmos, pico_dbfs, aviso, tomas[…]}} + «_resumen»
Reanudable y sin red: solo lee archivos.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402
import voz_fx as FX  # noqa: E402
import dsp_pro as D  # noqa: E402

NIVEL_MARCA_DB = {"aparte": -3.0, "ternura": -2.0}


def recortar(x, sr, db=-42.0, margen=0.03):
    """Quita el silencio de los extremos (umbral relativo al pico de la línea) dejando `margen` s."""
    h = max(1, int(0.01 * sr))
    n = len(x) // h
    if n < 3:
        return x
    rms = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)
    ref = np.percentile(rms, 98)
    act = np.where(20 * np.log10(rms / (ref + 1e-12)) > db)[0]
    if not len(act):
        return x
    a = max(0, int(act[0] * h - margen * sr))
    b = min(len(x), int((act[-1] + 1) * h + margen * sr))
    return x[a:b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mont", required=True)
    ap.add_argument("--informe", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lineas", default="")
    a = ap.parse_args()
    mont, out = Path(a.mont), Path(a.salida)
    (out / "linea").mkdir(parents=True, exist_ok=True)
    inf = json.loads(Path(a.informe).read_text())["por_linea"]
    L = {l["id"]: l for l in GL.lineas()}
    ids = a.lineas.split(",") if a.lineas else [i for i in L if i in inf]
    ids = [i for i in ids if i in inf]
    crudas, niv = {}, {}
    for i in ids:
        x, sr = sf.read(mont / (inf[i]["elegida"] + ".wav"), dtype="float32")
        x = x.mean(1) if x.ndim > 1 else x
        x = recortar(x, sr)
        crudas[i] = x
        niv[i] = FX.nivel_habla_db(x, sr)
    desv = {i: sum(NIVEL_MARCA_DB.get(m, 0.0) for m in L[i]["marcas"]) for i in ids}
    base = [niv[i] - desv[i] for i in ids]
    T = float(np.median(base))
    durs, met, ganancias = {}, {}, []
    for i in ids:
        g = float(np.clip(T + desv[i] - niv[i], -4.0, 4.0))
        ganancias.append(g)
        y = crudas[i] * 10 ** (g / 20)
        y, _ = D.limitador(y, sr, techo_db=-1.5)
        y = y.astype(np.float32)
        sf.write(out / "linea" / (i + ".wav"), y, sr)
        durs[i] = round(len(y) / sr, 3)
        v = inf[i]
        met[i] = dict(elegida=v["elegida"], similitud=v["similitud"], wer=v["wer"], arousal=v["arousal"], sps=v["articulacion_sil_s"], caida_final_st=v["caida_final_st"],
                      cortes_min=v["cortes_min"], palabras=v["palabras"], aviso=v["aviso"], ganancia_db=round(g, 2), pico_dbfs=round(float(20 * np.log10(np.abs(y).max() + 1e-9)), 2),
                      nivel_habla_db=round(float(FX.nivel_habla_db(y, sr)), 2), tomas=v["tomas"])
    resumen = dict(lineas=len(ids), nivel_objetivo_db=round(T, 2), ganancia_media_abs_db=round(float(np.mean(np.abs(ganancias))), 2) if ganancias else 0.0,
                   dur_total_s=round(sum(durs.values()), 1), sin_filtros=[i for i in ids if met[i]["aviso"]],
                   similitud_media=round(float(np.mean([met[i]["similitud"] for i in ids])), 3) if ids else None,
                   wer_medio=round(float(np.mean([met[i]["wer"] or 0 for i in ids])), 3) if ids else None,
                   caida_final_media_st=round(float(np.mean([met[i]["caida_final_st"] for i in ids])), 2) if ids else None)
    met["_resumen"] = resumen
    (out / "durs_v7.json").write_text(json.dumps(durs, indent=0, ensure_ascii=False))
    (out / "metricas.json").write_text(json.dumps(met, indent=1, ensure_ascii=False, default=float))
    print(json.dumps(resumen, ensure_ascii=False))


if __name__ == "__main__":
    main()
