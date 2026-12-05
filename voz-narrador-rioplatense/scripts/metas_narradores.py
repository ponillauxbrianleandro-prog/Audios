#!/usr/bin/env python3
"""Mide narradores reales graves y claros para fijar metas numéricas. Solo estadísticas: no se guarda ni se usa su audio como timbre.

Toma clips de los audiolibros de Educ.ar que ya perfiló perfil_narradores.py (CC BY-NC-SA: se usan solo
para medir, el audio extraído queda en $VOZ_TRABAJO y no se publica) y les pasa la ficha de oir.py.
Elige clips de voz masculina grave (tono mediano 80-105 Hz), con brillo normal de narrador (1-4 % de la
energía sobre 4 kHz), buena relación voz/ruido y 8-25 s de duración, a lo sumo uno por libro y `--por-libro` en total.

Uso: python3 metas_narradores.py [--por-libro 2] [--salida $VOZ_TRABAJO/perfil/metas_narradores.json]
"""
import argparse
import glob
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voz_comun import TRABAJO  # noqa: E402


def candidatos(por_libro):
    d = pd.read_pickle(TRABAJO / "perfil" / "educar_df.pkl")
    libros = json.loads((TRABAJO / "perfil" / "educar_masculinos.json").read_text())["libros_masculinos"]
    d = d[d.libro.isin(libros) & d.f0_mediana_hz.between(80, 105) & d.duracion_s.between(8, 25)
          & d.sobre_4khz_pct.between(1.0, 4.0) & (d.voz_ruido_db >= 40) & (d.pico_dbfs <= -1)]
    d = d.assign(fuera=(d.f0_mediana_hz - 92).abs() / 10 + (d.sobre_4khz_pct - 2.2).abs() / 2)
    return d.sort_values("fuera").groupby("libro").head(por_libro)


def extraer(claves):
    """Devuelve {clave: (señal, sr)} leyendo solo las filas pedidas de los parquet."""
    pedidas = {c.split("|")[1]: c for c in claves}
    out = {}
    for f in sorted(glob.glob(str(TRABAJO / "ref/educar/data/*.parquet"))):
        parte = Path(f).stem[6:11]
        for i, fila in enumerate(pq.read_table(f).to_pylist()):
            clave = f"{fila['audiobook']}|{parte}_{i:04d}"
            if clave in claves:
                x, sr = sf.read(io.BytesIO(fila["audio"]["bytes"]), dtype="float32", always_2d=True)
                out[clave] = (x.mean(axis=1), sr)
    return out


def resumen(fichas):
    def valores(ruta):
        v = []
        for f in fichas:
            o = f
            for k in ruta:
                o = o.get(k) if isinstance(o, dict) else None
            if isinstance(o, (int, float)):
                v.append(float(o))
        return v
    metricas = {
        "f0_mediana_hz": ("entonacion", "f0_mediana_hz"), "f0_rango_p5_p95_st": ("entonacion", "f0_rango_p5_p95_st"),
        "ritmo_articulacion_sil_s": ("entonacion", "ritmo_articulacion_sil_s"),
        "cuerpo_100_300_%": ("espectro", "cuerpo_100_300"), "calidez_300_800_%": ("espectro", "calidez_300_800"),
        "voz_800_2000_%": ("espectro", "voz_800_2000"), "presencia_2000_4000_%": ("espectro", "presencia_2000_4000"),
        "brillo_4000_8000_%": ("espectro", "brillo_4000_8000"), "pendiente_db_octava": ("espectro", "pendiente_db_octava"),
        "activacion": ("energia", "activacion"), "dominancia": ("energia", "dominancia"), "valencia": ("energia", "valencia"),
        "p_sintetica": ("voz_generada", "p_sintetica_media")}
    res = {}
    for nombre, ruta in metricas.items():
        v = valores(ruta)
        if v:
            res[nombre] = {"p25": round(float(np.percentile(v, 25)), 2), "mediana": round(float(np.median(v)), 2),
                           "p75": round(float(np.percentile(v, 75)), 2), "n": len(v)}
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--por-libro", type=int, default=2)
    ap.add_argument("--salida", default=str(TRABAJO / "perfil" / "metas_narradores.json"))
    a = ap.parse_args()
    from oir import oir
    c = candidatos(a.por_libro)
    print(f"{len(c)} clips de {c.libro.nunique()} libros")
    audio = extraer(set(c.clave))
    carpeta = TRABAJO / "narradores"
    carpeta.mkdir(exist_ok=True)
    fichas = []
    for _, fila in c.iterrows():
        x, sr = audio[fila.clave]
        ruta = carpeta / (fila.clave.replace("|", "_") + ".wav")
        sf.write(str(ruta), x, sr)
        f = oir(ruta)
        f["libro"] = fila.libro
        fichas.append(f)
        print(f"{fila.libro:16s} {f['duracion_s']:5.1f} s | F0 {f['entonacion'].get('f0_mediana_hz')} Hz, rango "
              f"{f['entonacion'].get('f0_rango_p5_p95_st')} st | brillo {f['espectro']['brillo_4000_8000']} % | "
              f"activ {f['energia']['activacion']} | sintética {f['voz_generada']['p_sintetica_media']}", flush=True)
    Path(a.salida).write_text(json.dumps({"fichas": fichas, "resumen": resumen(fichas)}, indent=1, ensure_ascii=False),
                              encoding="utf-8")
    print(json.dumps(resumen(fichas), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
