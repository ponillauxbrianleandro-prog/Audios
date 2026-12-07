#!/usr/bin/env python3
"""Mezcla y master del tango v12 — SIN saturación, SIN limitador de caja negra (se usa el de pico real de voice_ai/dsp_pro.py).

  voice_ai/.venv_ears/bin/python episodio-005-vetusodon/musica/master_tango.py [--stems carpeta] [--salida tango_v12] [--lufs -18.5] [--vueltas 2]

Qué hace (en este orden, y por qué):
  1. Une los stems de tango_v12.py con panorama de orquesta típica de tango (constante en potencia) y balance por LUFS de cada stem «tocando» (las cuerdas de VSCO salen
     20 dB más bajas que el piano: se compensa por ganancia, no con compresión).
  2. Cadena por instrumento (pedalboard): pasa-altos para limpiar barro, PASA-BAJOS 5–7 kHz en fuelle y violines (el «agudo» está ahí), pico a −2 dB en la zona
     «áspera» 2,5–3,5 kHz del fuelle y de los violines, estante −2 a −3 dB desde 4 kHz.
  3. Sala: reverberación por CONVOLUCIÓN con una respuesta al impulso propia (ruido decorrelacionado con decaimiento por bandas: graves duran más, agudos se apagan primero,
     reflexiones tempranas discretas). No hay IR libre en VSCO-2-CE, así que se genera por código (determinista; ir_sala.wav).
  4. Bus: compresor suave (1,8:1), estante −1,5 dB a 6 kHz, bucle «medir → decidir → corregir» de 2 vueltas contra el perfil espectral de la referencia tanguera del autor
     (solo se corrigen >4 kHz y hasta ±2,5 dB; los graves de la referencia no se imitan), normalizado a LUFS y limitador de pico real ≤ −1,5 dBTP.
Salida: <salida>.wav (24 bit), <salida>.mp3, informe JSON con las compuertas medidas.
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "voice_ai"))
import dsp_pro as D  # noqa: E402
from pedalboard import (Compressor, Convolution, Gain, HighShelfFilter, HighpassFilter,  # noqa: E402
                        LowShelfFilter, LowpassFilter, Pedalboard, PeakFilter)

SR = 44100
REF = AQUI / "ref" / "tango_referencia.mp3"

# parte: (capas {archivo: peso}, panorama, [efectos], LUFS objetivo del stem tocando, envío a la sala en dB respecto del seco)
PARTES = {
    "bn_lead": (dict(bn_lead_ms_acordeon=0.70, bn_lead_ms_tango=0.30), -0.05,
                [HighpassFilter(130), LowpassFilter(6200), PeakFilter(3000, -2.5, 1.0), HighShelfFilter(4200, -3.0, 0.7)], -23.0, -15),
    "bn_marc": (dict(bn_marc_ms_tango=0.60, bn_marc_ms_acordeon=0.40), -0.20,
                [HighpassFilter(160), LowpassFilter(4800), HighShelfFilter(3500, -2.0, 0.7)], -31.0, -20),
    "piano": ({"piano": 1.0}, -0.25,
              [HighpassFilter(38), PeakFilter(300, -1.5, 0.9), HighShelfFilter(5500, -2.5, 0.7), LowpassFilter(9500)], -27.0, -22),
    "bajo_pizz": ({"bajo_pizz": 1.0}, 0.0,
                  [HighpassFilter(34), PeakFilter(250, -1.5, 1.0), LowpassFilter(4500)], -27.0, -40),
    "bajo_arco": ({"bajo_arco": 1.0}, 0.05,
                  [HighpassFilter(34), LowpassFilter(4000)], -31.0, -28),
    "violines": ({"violines": 1.0}, -0.35,
                 [HighpassFilter(190), LowpassFilter(5800), PeakFilter(3200, -3.0, 0.9), HighShelfFilter(4000, -3.5, 0.7)], -31.0, -12),
    "violines_spic": ({"violines_spic": 1.0}, 0.35,
                      [HighpassFilter(220), LowpassFilter(5500), PeakFilter(3200, -2.5, 0.9), HighShelfFilter(4000, -3.0, 0.7)], -36.0, -14),
    "cellos": ({"cellos": 1.0}, 0.35,
               [HighpassFilter(65), LowpassFilter(4200), PeakFilter(900, -1.5, 0.8)], -33.0, -14),
    "violin_solo": ({"violin_solo": 1.0}, 0.12,
                    [HighpassFilter(210), LowpassFilter(6000), PeakFilter(3000, -3.0, 0.9), HighShelfFilter(4000, -3.0, 0.7)], -26.0, -11),
}


def ir_sala(ruta, rt60=1.5, seed=3):
    """Respuesta al impulso estéreo, decaimiento por bandas (graves 1,25× más largos, agudos 0,5×), 12 ms de pre-retardo y 8 reflexiones tempranas por canal."""
    rng = np.random.RandomState(seed)
    n = int(SR * (rt60 + 0.4))
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for c in range(2):
        ruido = rng.randn(n)
        capas = []
        for f0, f1, k in ((20, 350, 1.25), (350, 2500, 1.0), (2500, 9000, 0.55)):
            sos = signal.butter(4, [f0, f1], btype="bandpass", fs=SR, output="sos")
            capas.append(signal.sosfilt(sos, ruido) * np.exp(-6.908 * t / (rt60 * k)))
        cola = sum(capas)
        cola[: int(0.012 * SR)] = 0
        cola *= np.minimum(1.0, np.maximum(0.0, (t - 0.012) / 0.03))               # subida de 30 ms: sin «clic» al inicio de la cola
        temp = np.zeros(n)
        for j in range(8):
            ti = 0.012 + rng.uniform(0.004, 0.075)
            temp[int(ti * SR)] += (0.55 / (1 + j * 0.35)) * rng.choice([-1, 1])
        out[:, c] = cola / (np.abs(cola).max() + 1e-12) * 0.35 + temp * 0.5
    out /= np.abs(out).max()
    sf.write(ruta, out.astype(np.float32), SR, subtype="FLOAT")
    return ruta


# Contraste dinámico por sección (dB). Cada stem está nivelado por LUFS «tocando», lo que aplana el contraste que la partitura sí tiene: se devuelve acá, con un pase
# suave de 1,2 s en cada límite. C va más arriba porque su melodía está una octava abajo y es la sección que menos pega.
GANANCIA_SECCION = dict(intro=-2.5, A=-0.5, A2=0.0, B=-0.5, B2=0.0, C=1.5, C2=0.7, A3=0.5, puente=-1.8, A4=0.8, coda=0.0)


def envolvente_secciones(carpeta, n):
    f = json.loads((Path(carpeta) / "forma_v12.json").read_text())
    g = np.zeros(n)
    for i, sec in enumerate(f["secciones"]):
        a = int(sec["t_ini"] * SR)
        b = int(f["secciones"][i + 1]["t_ini"] * SR) if i + 1 < len(f["secciones"]) else n
        g[a:b] = GANANCIA_SECCION[sec["nombre"]]
    k = int(1.2 * SR)
    w = np.hanning(k) / np.hanning(k).sum()
    g = np.convolve(np.pad(g, (k // 2, k // 2), mode="edge"), w, mode="valid")[:n]
    return 10 ** (g / 20)


def leer(nombre, carpeta):
    x, sr = sf.read(str(Path(carpeta) / (nombre + ".wav")), dtype="float32")
    assert sr == SR, (nombre, sr)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    return x


def paneo(x, p):
    th = (p + 1.0) * np.pi / 4.0
    return x * np.array([np.cos(th) * np.sqrt(2), np.sin(th) * np.sqrt(2)], np.float32)


def cadena(x, efectos):
    return Pedalboard(efectos)(x.T.astype(np.float32), SR).T


def activo_lufs(x):
    return D.lufs(x.astype(np.float64), SR)


def mezclar(carpeta, ir, ajuste_hf=None, lufs=-18.5, techo=-1.5):
    n = 0
    stems = {}
    for parte, (capas, pan, efx, objetivo, envio) in PARTES.items():
        try:
            suma = None
            for arch, peso in capas.items():
                x = leer(arch, carpeta)
                if arch.endswith("ms_tango") and parte == "bn_lead":
                    x = np.concatenate([np.zeros((int(0.009 * SR), 2), np.float32), x])[: len(x)]        # 9 ms de retardo: la capa «tango» no se suma en fase con la «acordeón»
                suma = x * peso if suma is None else suma[: len(x)] + x[: len(suma)] * peso
        except FileNotFoundError:
            continue
        y = cadena(suma, efx)                                    # Pedalboard.__call__ reinicia el estado de los filtros (reset=True)
        y = paneo(y, pan)
        lu = activo_lufs(y)
        g = objetivo - lu
        y *= 10 ** (g / 20)
        stems[parte] = (y, envio, lu, g)
        n = max(n, len(y))
    seco = np.zeros((n, 2), np.float32)
    sala_in = np.zeros((n, 2), np.float32)
    for parte, (y, envio, lu, g) in stems.items():
        seco[: len(y)] += y
        sala_in[: len(y)] += y * 10 ** (envio / 20)
    conv = Pedalboard([Convolution(str(ir), mix=1.0), HighpassFilter(180), LowpassFilter(5200)])
    humedo = conv(sala_in.T, SR).T[:n] * 0.9
    pad = np.zeros((int(1.2 * SR), 2), np.float32)               # cola de la sala
    mezcla = np.concatenate([seco + humedo, pad])
    mezcla *= envolvente_secciones(carpeta, len(mezcla))[:, None]
    # --- bus
    efx_bus = [HighpassFilter(30), Compressor(threshold_db=-24, ratio=1.8, attack_ms=28, release_ms=240), HighShelfFilter(6000, -1.5, 0.7)]
    for f0, gdb in (ajuste_hf or []):
        efx_bus.append(PeakFilter(f0, gdb, 0.9))
    mezcla = cadena(mezcla, efx_bus)
    # --- LUFS y limitador de pico real
    g = lufs - activo_lufs(mezcla)
    mezcla = (mezcla * 10 ** (g / 20)).astype(np.float64)
    y, red = D.limitador(mezcla, SR, techo_db=techo)
    return y.astype(np.float32), dict(ganancia_bus_db=round(g, 2), reduccion_limitador_db=round(float(red), 2),
                                      stems={k: dict(lufs_antes=round(v[2], 1), ganancia_db=round(v[3], 1)) for k, v in stems.items()})


def perfil(x, sr=SR):
    xm = x.mean(1) if x.ndim > 1 else x
    b = D.bandas_db(xm, sr)
    return {k: round(float(v), 1) for k, v in b.items()} | dict(centroide=round(float(D.centroide_hz(xm, sr))))


def agudeza(x, sr=SR, ini=30.0, dur=12.0):
    """Agudeza (sharpness DIN 45692) con mosqito sobre un trecho a 70 dB SPL de convención; sirve para COMPARAR con la referencia (mismo nivel)."""
    import librosa
    from mosqito.sq_metrics import sharpness_din_st
    xm = x.mean(1) if x.ndim > 1 else x
    y = librosa.resample(xm[int(ini * sr): int((ini + dur) * sr)].astype(np.float64), orig_sr=sr, target_sr=48000)
    y = y * 2.0 * 2e-5 * 10 ** (70 / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    return float(sharpness_din_st(y, 48000, field_type="free"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stems", default=str(AQUI / "stems_v12"))
    ap.add_argument("--salida", default=str(AQUI / "tango_v12"))
    ap.add_argument("--lufs", type=float, default=-18.5)
    ap.add_argument("--vueltas", type=int, default=2)
    ap.add_argument("--sin-modelos", action="store_true", help="no correr PANNs/madmom (más rápido)")
    a = ap.parse_args()
    ir = AQUI / "ir_sala.wav"
    if not ir.exists():
        ir_sala(ir)
    import librosa
    ref, _ = librosa.load(str(REF), sr=SR, mono=False)
    ref = ref.T
    p_ref = perfil(ref)
    print("referencia", p_ref, flush=True)
    ajuste = []
    hist = []
    for v in range(a.vueltas + 1):
        y, info = mezclar(a.stems, ir, ajuste, a.lufs)
        p = perfil(y)
        hist.append(dict(vuelta=v, perfil=p, ajuste=list(ajuste)))
        print("vuelta", v, p, "ajuste", ajuste, flush=True)
        if v == a.vueltas:
            break
        # decidir: solo >4 kHz, ±2,5 dB como máximo, paso del 70 %
        ajuste = list(ajuste)
        for banda, f0 in (("b4k_8k", 5500), ("b8k_12k", 9500)):
            d = p_ref[banda] - p[banda]
            if abs(d) > 1.5:
                ya = sum(g for (f, g) in ajuste if f == f0)
                nuevo = float(np.clip(ya + 0.7 * d, -2.5, 2.5))
                ajuste = [(f, g) for (f, g) in ajuste if f != f0] + [(f0, round(nuevo, 2))]
    salida = Path(a.salida)
    sf.write(str(salida) + ".wav", y, SR, subtype="PCM_24")
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(salida) + ".wav", "-codec:a", "libmp3lame", "-b:a", "256k", str(salida) + ".mp3"], check=True)
    rep = dict(salida=str(salida), duracion_s=round(len(y) / SR, 1), lufs=round(D.lufs(y, SR), 2), pico_real_db=round(D.pico_real_db(y, SR), 2),
               recortes=int((np.abs(y) >= 0.999).sum()), perfil=perfil(y), referencia=p_ref, agudeza=round(agudeza(y), 3), agudeza_ref=round(agudeza(ref, ini=40.0), 3),
               info=info, vueltas=hist)
    if not a.sin_modelos:
        sys.path.insert(0, str(AQUI))
        import critico_musica as C
        rep["critico"] = C.medir(str(salida) + ".wav", seg=45.0, ini=60.0)
        rep["critico_ref"] = C.medir(str(REF), seg=45.0, ini=40.0)
    (Path(str(salida) + "_informe.json")).write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps({k: rep[k] for k in ("duracion_s", "lufs", "pico_real_db", "recortes", "perfil", "agudeza", "agudeza_ref")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
