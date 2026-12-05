#!/usr/bin/env python3
"""Mide voces de referencia en datasets abiertos y deja una tabla por frase/segmento.

- google: ylacombe/google-argentinian-spanish (config male). Voces masculinas argentinas de
  estudio, 13 hablantes. Sirve para elegir TIMBRE de referencia.
- educar: frizynn/asr-tts-rioplatense-audiobooks-argentina (Lecturas grabadas de Educ.ar,
  CC BY-NC-SA 4.0). Sirve SOLO para MEDIR ritmo, pausas y entonación de narradores reales;
  no se usa como timbre ni se redistribuye.

Uso: python3 perfil_narradores.py google|educar
Entrada: $VOZ_TRABAJO/ref/google-ar/male/*.parquet o $VOZ_TRABAJO/ref/educar/data/*.parquet
Salida: $VOZ_TRABAJO/perfil/<fuente>_filas.csv
"""
import glob
import io
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir import medir_señal  # noqa: E402
from voz_comun import TRABAJO, silabas  # noqa: E402


def medir_fila(args):
    clave, texto, crudo = args
    try:
        x, sr = sf.read(io.BytesIO(crudo), dtype="float32", always_2d=True)
        x = x.mean(axis=1)
        r, _ = medir_señal(x, sr, nombre=str(clave))
    except Exception as e:  # una fila rota no debe frenar las otras 2700
        return {"clave": clave, "error": f"{type(e).__name__}: {e}"}
    s = silabas(texto)
    pausas = r["pausas"]
    habla = r["duracion_s"] - r["inicio_voz_s"] - r["silencio_final_s"]
    articulando = max(habla - sum(d for _, d in pausas), 0.3)
    return {
        "clave": clave, "texto": texto, "silabas": s, "duracion_s": r["duracion_s"],
        "inicio_voz_s": r["inicio_voz_s"], "silencio_final_s": r["silencio_final_s"],
        "habla_s": round(habla, 3), "pausas_n": r["pausas_n"],
        "pausas_s": round(sum(d for _, d in pausas), 3),
        "pausas_dur": ";".join(str(d) for _, d in pausas),
        "ritmo_articulacion": round(s / articulando, 2), "ritmo_global": round(s / max(habla, 0.3), 2),
        "f0_mediana_hz": r["f0_mediana_hz"], "f0_rango_st": r["f0_rango_p5_p95_st"],
        "f0_desvio_st": r["f0_desvio_st"], "saltos_7st": r["f0_saltos_mayores_7st"],
        "hnr_db": r["hnr_db"], "jitter_pct": r["jitter_local_pct"], "shimmer_pct": r["shimmer_local_pct"],
        "piso_ruido_db": r["piso_ruido_db"], "voz_ruido_db": r["relacion_voz_ruido_db"],
        "sobre_4khz_pct": r["energia_sobre_4khz_pct"], "pico_dbfs": r["pico_muestra_dbfs"],
    }


def filas(fuente):
    if fuente == "google":
        for f in sorted(glob.glob(str(TRABAJO / "ref/google-ar/male/*.parquet"))):
            for i, fila in enumerate(pq.read_table(f).to_pylist()):
                yield f"g{fila['speaker_id']}_{Path(f).stem[6:11]}_{i:04d}", fila["text"], fila["audio"]["bytes"]
    else:
        for f in sorted(glob.glob(str(TRABAJO / "ref/educar/data/*.parquet"))):
            for i, fila in enumerate(pq.read_table(f).to_pylist()):
                yield f"{fila['audiobook']}|{Path(f).stem[6:11]}_{i:04d}", fila["text"], fila["audio"]["bytes"]


def main():
    fuente = sys.argv[1] if len(sys.argv) > 1 else "google"
    destino = TRABAJO / "perfil"
    destino.mkdir(exist_ok=True)
    with Pool(4) as p:
        res = list(p.imap(medir_fila, filas(fuente), chunksize=8))
    df = pd.DataFrame(res)
    errores = df["error"].notna().sum() if "error" in df else 0
    df.to_csv(destino / f"{fuente}_filas.csv", index=False)
    print(f"{fuente}: {len(df)} filas, {errores} con error -> {destino / (fuente + '_filas.csv')}")


if __name__ == "__main__":
    main()
