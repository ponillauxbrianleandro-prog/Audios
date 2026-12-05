#!/usr/bin/env python3
"""Busca hombres adultos rioplatenses en Common Voice (CC0) y mide sus clips para usarlos de referencia.

Common Voice trae edad, género y acento declarados por cada voluntario; acá se filtra por
acento "Rioplatense", género masculino y 30 años o más, y después se mide cada clip (ruido,
tono, calidad) y se estima edad y género con un modelo, para no fiarse solo de la etiqueta.

Entrada: $VOZ_TRABAJO/ref/cv-es/es/*.parquet (fixie-ai/common_voice_17_0, descargados antes)
         $VOZ_TRABAJO/perfil/cv_meta.pkl (client_id, age, gender, accent, archivo, fila)
Salida:  $VOZ_TRABAJO/perfil/cv_candidatos.csv y $VOZ_TRABAJO/ref/cv-clips/<id>.wav
Uso: python3 preparar_referencias.py
"""
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir import medir_señal  # noqa: E402
from voz_comun import TRABAJO, edad_genero  # noqa: E402

EDADES = ["thirties", "fourties", "fifties", "sixties"]


def main():
    meta = pd.read_pickle(TRABAJO / "perfil" / "cv_meta.pkl")
    sel = meta[meta.accent.fillna("").str.startswith("Rioplatense")
               & (meta.gender == "male_masculine") & meta.age.isin(EDADES)].copy()
    print(f"{len(sel)} clips de {sel.client_id.nunique()} hombres rioplatenses de 30+", flush=True)
    destino = TRABAJO / "ref" / "cv-clips"
    destino.mkdir(parents=True, exist_ok=True)

    filas = []
    for archivo, g in sel.groupby("archivo"):
        tabla = pq.read_table(TRABAJO / "ref" / "cv-es" / "es" / archivo,
                              columns=["audio", "sentence"]).to_pylist()
        for _, m in g.iterrows():
            r = tabla[int(m.fila)]
            x, sr = sf.read(io.BytesIO(r["audio"]["bytes"]), dtype="float32", always_2d=True)
            x = x.mean(axis=1)
            ident = f"cv{m.client_id[:6]}_{archivo[:4]}{archivo[5:10]}_{int(m.fila):04d}"
            med, _ = medir_señal(x, sr, ident)
            sf.write(str(destino / f"{ident}.wav"), x, sr, subtype="PCM_16")
            fila = {"id": ident, "hablante": m.client_id[:12], "edad_decl": m.age, "frase": r["sentence"],
                    "dur_s": med["duracion_s"], "f0_hz": med["f0_mediana_hz"], "hnr_db": med["hnr_db"],
                    "voz_ruido_db": med["relacion_voz_ruido_db"], "piso_db": med["piso_ruido_db"],
                    "pico_dbfs": med["pico_muestra_dbfs"], "inicio_s": med["inicio_voz_s"],
                    "final_s": med["silencio_final_s"], "sobre_4khz_pct": med["energia_sobre_4khz_pct"]}
            filas.append(fila)
        print(f"  {archivo}: {len(g)} clips medidos", flush=True)
    df = pd.DataFrame(filas)

    # edad y género estimados solo para los clips que pasan un primer filtro de calidad
    bueno = df[(df.voz_ruido_db >= 35) & (df.pico_dbfs <= -0.5) & df.f0_hz.between(80, 140)]
    print(f"{len(bueno)} de {len(df)} clips pasan el filtro de ruido y tono; estimando edad y género", flush=True)
    for i in bueno.index:
        x, sr = sf.read(str(destino / f"{df.at[i, 'id']}.wav"), dtype="float32")
        e = edad_genero(x, sr)
        df.at[i, "edad_est"] = e["edad_anios"]
        df.at[i, "p_hombre"] = e["p_hombre"]
    df.to_csv(TRABAJO / "perfil" / "cv_candidatos.csv", index=False)
    print("listo ->", TRABAJO / "perfil" / "cv_candidatos.csv", flush=True)


if __name__ == "__main__":
    main()
