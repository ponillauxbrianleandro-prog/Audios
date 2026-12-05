#!/usr/bin/env python3
"""Mide una grabación de voz y dibuja lo que se midió, para no editar a ciegas.

Calcula con Praat (parselmouth): tono (F0), calidad de voz (HNR, jitter, shimmer),
intensidad, pausas, ritmo (núcleos silábicos) y ruido de fondo; con ffmpeg: sonoridad
(LUFS) y pico real. Dibuja espectrograma + F0 + intensidad con las pausas marcadas.

Requiere: pip install praat-parselmouth librosa soundfile matplotlib scipy, y ffmpeg.
Uso: python3 medir.py audio.wav [--json salida.json] [--grafico salida.png] [--desde 0 --hasta 20]
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import parselmouth
import soundfile as sf
from parselmouth.praat import call
from scipy.signal import find_peaks

PASO = 0.01  # segundos entre mediciones de tono e intensidad
PAUSA_MIN = 0.15  # segundos de silencio para contarlo como pausa
CAIDA_PAUSA_DB = 25.0  # una pausa es lo que queda más de 25 dB bajo el nivel de la voz


def cargar(ruta):
    """Devuelve (señal mono float32, frecuencia de muestreo)."""
    x, sr = sf.read(str(ruta), dtype="float32", always_2d=True)
    return x.mean(axis=1), sr


def semitonos(f0, ref):
    return 12 * np.log2(np.asarray(f0) / ref)


def sonoridad(ruta):
    """LUFS integrados, rango de sonoridad y pico real, según ffmpeg (EBU R128)."""
    salida = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(ruta), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    resumen = salida[salida.rfind("Summary:"):]
    def buscar(patron):
        m = re.search(patron, resumen)
        return float(m.group(1)) if m else None
    return {
        "lufs": buscar(r"I:\s+(-?[\d.]+) LUFS"),
        "rango_lu": buscar(r"LRA:\s+(-?[\d.]+) LU"),
        "pico_real_dbtp": buscar(r"Peak:\s+(-?[\d.]+) dBFS"),
    }


def pausas(intensidad, tiempos, umbral):
    """Silencios (inicio, duración) de al menos PAUSA_MIN, sin contar los de los extremos."""
    callado = intensidad < umbral
    con_voz = np.where(~callado)[0]
    if len(con_voz) == 0:
        return [], 0.0, 0.0
    primero, ultimo = con_voz[0], con_voz[-1]
    salida, i = [], primero
    while i <= ultimo:
        if callado[i]:
            j = i
            while j <= ultimo and callado[j]:
                j += 1
            duracion = (j - i) * PASO
            if duracion >= PAUSA_MIN:
                salida.append((float(tiempos[i]), round(duracion, 3)))
            i = j
        else:
            i += 1
    return salida, float(tiempos[primero]), float(tiempos[ultimo])


def nucleos_silabicos(intensidad, tono_ok, umbral):
    """Cuenta picos de intensidad con voz (método de De Jong y Wempe, simplificado)."""
    suave = np.convolve(intensidad, np.ones(3) / 3, mode="same")
    picos, _ = find_peaks(suave, prominence=2.0, distance=int(0.08 / PASO))
    return [int(p) for p in picos if suave[p] > umbral and p < len(tono_ok) and tono_ok[p]]


def medir(ruta, desde=None, hasta=None):
    """Mide un archivo (opcionalmente solo entre `desde` y `hasta` segundos)."""
    ruta = Path(ruta)
    x, sr = cargar(ruta)
    ini = int((desde or 0) * sr)
    fin = int(hasta * sr) if hasta else len(x)
    r, datos = medir_señal(x[ini:fin], sr, ruta.name, desde or 0.0)
    if desde is None and hasta is None:
        r.update(sonoridad(ruta))
    return r, datos


def medir_señal(x, sr, nombre="señal", desde=0.0):
    """Mide una señal mono en memoria. Devuelve (medidas, datos para dibujar)."""
    x = np.asarray(x, dtype=np.float32)
    sonido = parselmouth.Sound(x.astype(np.float64), sampling_frequency=sr)
    duracion = len(x) / sr

    tono = sonido.to_pitch_ac(time_step=PASO, pitch_floor=60, pitch_ceiling=300,
                              voicing_threshold=0.5, octave_jump_cost=0.9)
    f0_todos = tono.selected_array["frequency"]
    sonoro = f0_todos > 0
    f0 = f0_todos[sonoro]
    mediana = float(np.median(f0)) if len(f0) else 0.0
    st = semitonos(f0, mediana) if len(f0) else np.array([])
    saltos = int(np.sum(np.abs(np.diff(semitonos(f0, mediana))) > 7)) if len(f0) > 1 else 0

    armonicidad = sonido.to_harmonicity_cc(time_step=PASO, minimum_pitch=75)
    hnr = armonicidad.values[0]
    hnr = hnr[hnr > -100]
    pp = call(sonido, "To PointProcess (periodic, cc)", 60, 300)
    jitter = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([sonido, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)

    inten = sonido.to_intensity(minimum_pitch=100, time_step=PASO)
    db = inten.values[0]
    tiempos = inten.xs()
    nivel_voz = float(np.percentile(db, 90))
    piso_ruido = float(np.percentile(db, 5))
    umbral = nivel_voz - CAIDA_PAUSA_DB
    lista, t_ini, t_fin = pausas(db, tiempos, umbral)

    n = min(len(db), len(sonoro))
    nucleos = nucleos_silabicos(db[:n], sonoro[:n], umbral)
    habla_total = max(t_fin - t_ini, 1e-6)
    tiempo_pausas = sum(d for _, d in lista)
    tiempo_habla = max(habla_total - tiempo_pausas, 1e-6)

    espectro = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    frec = np.fft.rfftfreq(len(x), 1 / sr)
    total = espectro.sum() + 1e-20
    acumulado = np.cumsum(espectro) / total

    r = {
        "archivo": nombre,
        "duracion_s": round(duracion, 2),
        "frecuencia_hz": sr,
        "f0_mediana_hz": round(mediana, 1),
        "f0_p5_hz": round(float(np.percentile(f0, 5)), 1) if len(f0) else None,
        "f0_p95_hz": round(float(np.percentile(f0, 95)), 1) if len(f0) else None,
        "f0_rango_p5_p95_st": round(float(np.percentile(st, 95) - np.percentile(st, 5)), 2) if len(st) else None,
        "f0_desvio_st": round(float(np.std(st)), 2) if len(st) else None,
        "f0_saltos_mayores_7st": saltos,
        "sonoridad_fraccion": round(float(sonoro.mean()), 3),
        "hnr_db": round(float(np.mean(hnr)), 1) if len(hnr) else None,
        "jitter_local_pct": round(jitter * 100, 2),
        "shimmer_local_pct": round(shimmer * 100, 2),
        "nivel_voz_db": round(nivel_voz, 1),
        "piso_ruido_db": round(piso_ruido, 1),
        "relacion_voz_ruido_db": round(nivel_voz - piso_ruido, 1),
        "pausas_n": len(lista),
        "pausas_por_minuto": round(len(lista) / habla_total * 60, 1),
        "pausas_duracion_media_s": round(float(np.mean([d for _, d in lista])), 3) if lista else 0.0,
        "pausas_duracion_max_s": round(float(max((d for _, d in lista), default=0.0)), 3),
        "pausas_fraccion_tiempo": round(tiempo_pausas / habla_total, 3),
        "pausas": lista,
        "silabas_detectadas": len(nucleos),
        "ritmo_articulacion_sil_s": round(len(nucleos) / tiempo_habla, 2),
        "ritmo_global_sil_s": round(len(nucleos) / habla_total, 2),
        "energia_sobre_4khz_pct": round(float(100 * espectro[frec >= 4000].sum() / total), 2),
        "frecuencia_95pct_energia_hz": int(frec[np.searchsorted(acumulado, 0.95)]),
        "pico_muestra_dbfs": round(float(20 * np.log10(np.max(np.abs(x)) + 1e-12)), 1),
    }
    r["inicio_voz_s"] = round(t_ini, 3)
    r["silencio_final_s"] = round(duracion - t_fin, 3)
    return r, {"x": x, "sr": sr, "tono": tono, "db": db, "tiempos": tiempos,
               "umbral": umbral, "pausas": lista, "desde": desde}


def dibujar(datos, destino, titulo=""):
    """Espectrograma (hasta 11 kHz) con F0 encima, y debajo la intensidad con las pausas."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import librosa

    x, sr, d0 = datos["x"], datos["sr"], datos["desde"]
    dur = len(x) / sr
    ancho = max(12, min(40, dur * 0.35))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(ancho, 6.4), sharex=True,
                                 gridspec_kw={"height_ratios": [3, 1]})
    S = librosa.amplitude_to_db(np.abs(librosa.stft(x, n_fft=1024, hop_length=128)), ref=np.max)
    img = a1.imshow(S, origin="lower", aspect="auto", cmap="magma", vmin=-80, vmax=0,
                    extent=[d0, d0 + dur, 0, sr / 2 / 1000])
    a1.set_ylim(0, min(11, sr / 2000))
    a1.set_ylabel("kHz")
    t_f0 = datos["tono"].xs() + d0
    f0 = datos["tono"].selected_array["frequency"]
    a1.scatter(t_f0[f0 > 0], np.minimum(f0[f0 > 0] / 1000 * 10, 10.9), s=2, c="cyan",
               label="F0 (×10, en kHz)")
    a1.legend(loc="upper right", fontsize=8)
    a1.set_title(titulo)
    a2.plot(datos["tiempos"][:len(datos["db"])] + d0, datos["db"], lw=0.8, color="black")
    a2.axhline(datos["umbral"], color="tab:red", lw=0.8, ls="--", label="umbral de pausa")
    for ini, du in datos["pausas"]:
        a2.axvspan(ini + d0, ini + d0 + du, color="tab:orange", alpha=0.35)
    a2.set_ylabel("dB")
    a2.set_xlabel("segundos")
    a2.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(destino, dpi=100)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("--json")
    ap.add_argument("--grafico")
    ap.add_argument("--desde", type=float)
    ap.add_argument("--hasta", type=float)
    a = ap.parse_args()
    r, datos = medir(a.audio, a.desde, a.hasta)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.grafico:
        dibujar(datos, a.grafico, Path(a.audio).name)
    mostrar = {k: v for k, v in r.items() if k != "pausas"}
    print(json.dumps(mostrar, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
