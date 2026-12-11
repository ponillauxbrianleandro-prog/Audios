#!/usr/bin/env python3
"""Evaluación del bake-off de la ronda 5: mide cada .wav contra la VOZ NUEVA (voz_nueva2) con los mismos «oídos» de siempre.

  voice_ai/.venv_eval/bin/python voice_ai/ronda5/evaluar5.py  ARCHIVO.wav[:clave_texto] ...  [--json salida.json]

El nombre del archivo `motor__clave.wav` decide el texto esperado (clave de textos_prueba.TODOS); o se da `archivo.wav:clave`.
Mide: parecido de hablante contra los 5 trozos de su audio (techo medido de su propio audio ≈ 0,83), WER, DNSMOS, ritmo, y estabilidad
(saltos, hipos, caída final, grupos/min…), comparada con `ronda4/diag_nueva2.json`. No decide nada: solo escribe números.
"""
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
VOZ = AQUI.parent
sys.path.insert(0, str(VOZ))
sys.path.insert(0, str(AQUI))
import ritmo_voz as RV  # noqa: E402
import medir_estabilidad as ME  # noqa: E402
from ojos_voz import OjosVoz  # noqa: E402
from textos_prueba import TODOS  # noqa: E402

REFS = sorted((AQUI / "ref").glob("c[1-5].wav"))
META = json.loads((VOZ / "ronda4" / "diag_nueva2.json").read_text())


def _acotar(ruta):
    """Si el audio pasa de ±1 (algunos motores lo entregan así) se escala a pico 0,80 en un .wav temporal: DNSMOS no acepta más y el nivel no es una métrica aquí."""
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(str(ruta), dtype="float32")
    pico = float(np.abs(x).max())
    if pico <= 0.85:
        return ruta
    tmp = AQUI / "bake" / "_tmp_acotado.wav"
    sf.write(tmp, x * (0.80 / pico), sr)
    return tmp


def medir_todo(o, ruta, clave=None):
    texto = TODOS.get(clave) if clave else None
    ruta = _acotar(ruta)
    r = o.medir(ruta, texto=texto)
    x = RV.cargar16(ruta)
    pal = RV.palabras_whisper(x)
    est = ME.estabilidad(x, pal)
    for k in ("f0_mediana_hz", "saltos_f0_intra_min", "saltos_entre_palabras_min", "rafagas_agudas_min", "cortes_sonoros_min", "caida_final_frase_st",
              "grupos_min", "palabras_por_grupo_mediana", "pct_tiempo_en_pausa", "centroide_hz", "grave_medio_db", "zigzag_palabras_st"):
        if k in est:
            r["e_" + k] = est[k]
    return r


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sal = None
    if "--json" in sys.argv:
        sal = Path(sys.argv[sys.argv.index("--json") + 1])
        args = [a for a in args if a != str(sal)]
    o = OjosVoz(refs=REFS, con_arousal=False)
    res = {}
    for a in args:
        ruta, _, clave = a.partition(":")
        clave = clave or Path(ruta).stem.split("__")[-1]
        r = medir_todo(o, ruta, clave)
        res[Path(ruta).name] = r
        print(Path(ruta).name, "sim", r["similitud_hablante"], "wer", r.get("wer"), "dnsmos", r["dnsmos_ovrl"],
              "| f0", r.get("e_f0_mediana_hz"), "saltos", r.get("e_saltos_f0_intra_min"), "hipos", r.get("e_cortes_sonoros_min"),
              "caida", r.get("e_caida_final_frase_st"), "grupos/min", r.get("e_grupos_min"), "pausa%", r.get("e_pct_tiempo_en_pausa"), flush=True)
    if sal:
        sal.write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
