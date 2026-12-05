#!/usr/bin/env python3
"""Mide audios de la narración con el kit de la voz V2-Y (los «oídos» por métricas) y las compara con las metas.

  voice_ai/.venv_eval/bin/python medir_lineas.py narracion_v5/linea/05b_3_m2.wav narracion_v5/linea/05b_3_y.wav [--sin-asr]

El texto de referencia sale de guion_lineas (id = nombre antes del primer «_» extra: 05b_3_m2 -> 05b_3).
Metas: ECAPA vs V2-Y >= 0,80 · F0 mediana 93-102 Hz · rango p5-p95 12-16 st · WER <= 0,05 · UTMOSv2/UTMOS22 >= V2-Y (2,46 con ventanas).
"""
import json
import os
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT = AQUI / "kit_voz_v2y" / "voz-narrador-rioplatense"
os.environ.setdefault("VOZ_TRABAJO", str(AQUI / "trabajo_v2"))
os.environ.setdefault("VOZ_MODELO_WHISPER", str(AQUI / "trabajo_v2" / "modelos" / "whisper-large-v3"))
sys.path.insert(0, str(KIT / "scripts"))
sys.path.insert(0, str(AQUI))

import evaluar as EV  # noqa: E402
import guion_lineas  # noqa: E402

REF_V2Y = KIT / "voz-final" / "voz_V2_Y.flac"


def id_de(ruta):
    m = re.match(r"^(\d+[a-z]?_\d+)", Path(ruta).stem)
    return m.group(1) if m else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    asr = "--sin-asr" not in sys.argv
    L = {x["id"]: x for x in guion_lineas.lineas()}
    filas = []
    for a in args:
        i = id_de(a)
        texto = L[i]["pantalla"] if i in L else None
        r = EV.evaluar(a, texto, None, [REF_V2Y], None, asr)
        m = r["medidas"]
        fila = dict(archivo=Path(a).name,
                    dur=m["duracion_s"], f0=m["f0_mediana_hz"], rango=m["f0_rango_p5_p95_st"], lufs=m.get("lufs"),
                    hnr=m["hnr_db"], sil_s=m["ritmo_articulacion_sil_s"], pausas=m["pausas_fraccion_tiempo"],
                    utmos=r["naturalidad"]["utmos22"], dns=r["naturalidad"]["dnsmos"]["ovrl"],
                    ecapa=r["parecido_timbre"].get("con_ref_voz_V2_Y"),
                    wer=r.get("inteligibilidad", {}).get("wer_vs_original"),
                    hombre=r["edad_genero"]["p_hombre"], edad=r["edad_genero"]["edad_mediana"])
        filas.append(fila)
        print(json.dumps(fila, ensure_ascii=False), flush=True)
    if filas:
        print("\n%-22s %5s %6s %6s %6s %5s %6s %6s %5s %6s" % ("archivo", "dur", "F0", "rango", "UTMOS", "DNS", "ECAPA", "WER", "HNR", "sil/s"))
        for f in filas:
            print("%-22s %5.1f %6.1f %6.1f %6.2f %5.2f %6s %6s %5.1f %6.2f" % (
                f["archivo"][:22], f["dur"], f["f0"], f["rango"], f["utmos"], f["dns"], f["ecapa"], f["wer"], f["hnr"], f["sil_s"]))


if __name__ == "__main__":
    main()
