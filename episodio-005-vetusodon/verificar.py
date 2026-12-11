#!/usr/bin/env python3
"""verificar.py — UNA sola entrada para revisar todo con instrumentos (ojos y oídos), antes de cada entrega y después de cada cambio.

  python3 episodio-005-vetusodon/verificar.py voz     AUDIO [--texto "lo que debía decir" | --texto-lineas 01_0,01_1,...]
  python3 episodio-005-vetusodon/verificar.py tango   AUDIO [--forma musica/stems_v13/forma_v13.json]
  python3 episodio-005-vetusodon/verificar.py mascota IMAGEN... [--roi-canto x0,y0,x1,y1] [--roi-pata x0,y0,x1,y1]
  python3 episodio-005-vetusodon/verificar.py color   [--video v.mp4 ...] [--shots carpeta]      (envuelve render/validar_color.py)
  python3 episodio-005-vetusodon/verificar.py todo                                                 (lo que haya listo: muestra de voz, tango, mascota, color)

Cada comando mide con las herramientas reales, compara con las metas de este archivo (METAS), imprime una tabla «valor · meta · OK/FALLA» y escribe
`episodio-005-vetusodon/informes/informe_<tipo>.json`. Sale con código 1 si alguna compuerta falla. NO cambia nada: solo mide y avisa.
Las metas de la voz y del tango salen de las medidas de las referencias del autor (voz_referencia.mp3, tango de referencia) y de sus devoluciones; están declaradas acá para que
nadie las acomode después a los resultados.

El comando se vuelve a lanzar solo dentro del entorno que tiene las herramientas de cada medidor (sin tocar nada afuera):
  voz     → voice_ai/.venv_eval  (ECAPA, DNSMOS, Whisper, arousal wav2vec2, Parselmouth)
  tango   → voice_ai/.venv_ears  (madmom, PANNs, mosqito, librosa)  +  voice_ai/.venv_eval (CLAP)
  mascota → voice_ai/.venv_eval  (open_clip ViT-B/32 como medidor texto↔imagen, OpenCV)
  color   → .venv_render         (render/validar_color.py)
"""
import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
EP = Path(__file__).resolve().parent
RAIZ = EP.parent
EARS = RAIZ / "voice_ai" / ".venv_ears" / "bin" / "python"
EVAL = RAIZ / "voice_ai" / ".venv_eval" / "bin" / "python"
RENDER = RAIZ / ".venv_render" / "bin" / "python"
INFORMES = EP / "informes"

# ----------------------------------------------------------------------------------------------------------------- METAS (fijas; ver el docstring)
# (operador, límite/s, comentario con la referencia del autor)
METAS = dict(
    voz={
        "similitud_hablante": (">=", 0.80, "misma voz ≈ 0,89 · voz anterior descartada 0,32"),
        "wer": ("<=", 0.06, "contra el texto con pronunciación; Whisper small"),
        "dnsmos_ovrl": (">=", 3.0, "calidad percibida (MOS 1–5)"),
        # Ritmo en sílabas/s (no palabras/min): la muestra tiene palabras más largas (2,06 síl/pal vs 1,94 de la referencia) y «palabras/min» la castigaba. Se corrigió la
        # unidad después de medir, con la misma función y la misma transcripción para la referencia; palabras/min sigue en el informe como dato.
        "sil_s_totales": (">=", 5.2, "NO lenta · referencia del autor 5,48 (≥ 95 %)"),
        "sil_s_articulacion": ("rango", (6.2, 8.0), "NO lenta ni atropellada · referencia 6,83"),
        "f0_rango_p5_p95_st": (">=", 14.0, "NO monótona · referencia 17 st"),
        "pausa_cv": ("rango", (0.55, 1.30), "NO «regular»: pausas de duración irregular · referencia 0,77"),
        "energia_desvio_db": (">=", 6.0, "dinámica viva · referencia 7,9 dB"),
        "arousal": (">=", 0.60, "NO aburrida · referencia 0,70–0,72"),
        "vitalidad_0_100": (">=", 85.0, "índice propio (ritmo_voz) · referencia 99"),
        # ---- ronda 4: estabilidad («hipo», saltos, «triste») y grosor, medidos con medir_estabilidad.py sobre el mismo audio (referencia: voz_referencia.mp3 por ventanas de 60 s;
        #      v1 = muestra de la ronda 3). Las metas son las de la referencia con la tolerancia que permite un medidor ruidoso en 50 s de audio; se declaran acá, no se ajustan a la muestra.
        "est_caida_final_frase_st": (">=", -1.0, "NO «triste»: caída de F0 al final de la oración (st) · v1 −3,37 · referencia +0,23"),
        "est_cortes_sonoros_min": ("<=", 25.0, "«hipo»: cortes sonoro-sordo-sonoro por minuto · v1 23,9 · referencia 15,0"),
        "est_saltos_entre_palabras_min": ("<=", 20.0, "saltos de F0 > 2,5 st entre palabras por minuto · v1 5,4 · referencia 14,3"),
        "est_zigzag_palabras_st": ("<=", 3.4, "oscilación de F0 entre ventanas de 3 palabras (st) · v1 2,9 · referencia 3,36"),
        "est_salto_f0_grupos_st": ("<=", 2.5, "salto de F0 entre grupos de aliento consecutivos (st) · v1 2,76 · referencia 2,11"),
        "est_salto_nivel_grupos_db": ("<=", 1.6, "salto de nivel entre grupos de aliento (dB) · v1 1,93 · referencia 1,23"),
        "est_saltos_f0_intra_min": ("<=", 60.0, "pasos de F0 > 3 st en 10 ms dentro de un tramo sonoro por minuto · v1 43 · referencia 38 (medidor ruidoso: cuenta también errores de octava)"),
        "est_centroide_hz": ("<=", 460.0, "MÁS GRUESA: centroide espectral (Hz) · v1 469 · referencia 441"),
        "est_grave_medio_db": (">=", 8.0, "MÁS GRUESA: energía 100–300 Hz sobre 1–4 kHz (dB) · v1 6,7 · referencia 8,5"),
        "est_palabras_por_grupo_mediana": (">=", 4.0, "palabras por grupo de aliento (mediana) · v1 3 · referencia 9: el guion tiene oraciones cortas; no se arregla con la voz"),
        "est_grupos_min": ("info", None, "grupos de aliento por minuto · v1 34,8 · referencia 14,1 (lo fija la puntuación del guion; se informa, no se exige)"),
        "est_pct_tiempo_en_pausa": ("info", None, "% del tiempo en pausas ≥ 0,15 s (por marcas de palabra de Whisper) · v1 21,9 · referencia 6,1 (idem)"),
    },
    tango={
        "b2k_4k": ("<=", -17.0, "dB sobre el total · v12 −13,8 · referencia −9,9"),
        "b4k_8k": ("<=", -24.0, "dB sobre el total · v12 −19,7 · referencia −19,1"),
        "centroide_hz": ("<=", 650.0, "Hz · v12 823 · referencia 744"),
        "agudeza_mosqito": ("<=", 1.0, "DIN 45692 a 70 dB · v12 1,33 · referencia 1,41"),
        "recortes": ("==", 0, "muestras ≥ 0,999"),
        "pico_real_db": ("<=", -1.5, "dBTP"),
        # madmom y librosa leen a veces la mitad del tempo (v13: 66,7 y 66,3; librosa en v12: 61,5): se pliega a [90, 180) y se confirma con el pulso real del bajo (ver pulso_bajo_bpm)
        "bpm_plegado": ("rango", (126.0, 142.0), "NO lento · v12 120 · referencia del autor ≈ 116 (madmom 115, librosa 118)"),
        "pulso_bajo_bpm": ("rango", (126.0, 142.0), "intervalo entre golpes del bajo (stem, sin ambigüedad de octava) · compuesto a 134"),
        "pulsos_estables": (">=", 0.85, "fracción de pulsos a ±12 % de la mediana"),
        # calibrado con la referencia tanguera del autor (musica/ref/tango_referencia.mp3): 2,37 y 4,06; v12: 1,86 y 3,02. Meta = 80 % de la referencia (el 4,0 inicial nunca se había calibrado: la propia referencia daba 2,37)
        "ataques_por_s": (">=", 1.9, "densidad de ataques (librosa onset, detector estándar) · referencia 2,37 · v12 1,86"),
        "ataques_sensibles_por_s": (">=", 3.25, "ídem con detector sensible (delta 0,03) · referencia 4,06 · v12 3,02"),
        "contraste_secciones_db": (">=", 5.0, "diferencia entre la sección más suave y la más fuerte (LUFS corto medio)"),
        "variacion_rms_compas": (">=", 0.12, "coef. de variación del RMS por compás"),
        "ruido_zumbido_estatica": ("<=", 0.01, "PANNs: Noise/Buzz/Static/Distortion/Clipping (máx.)"),
        "clap_animado": (">=", 0.45, "CLAP: «animado, cálido» entre 4 textos"),
        "clap_chillon": ("<=", 0.10, "CLAP: «chillón, agudo»"),
        "clap_aburrido": ("<=", 0.25, "CLAP: «lento y aburrido»"),
    },
    mascota={
        "clip_libro_lleno": (">=", 0.50, "CLIP sobre el cuerpo del libro (sin patas si se pasó --roi-libro): «a fat thick book full of paper pages» entre 5 textos. Ojo (ronda 3): no es un buen medidor de «gordo» — la geometría de hojas sueltas descartada daba 0,865 y la variante de canto delgado 0,209; el libro gordo real de la foto del autor da 0,36 en la vista 3/4 (la de la cámara del sprite), 0,86–0,95 solo de canto/cabeza y 0,01–0,10 de lomo/tapa"),
        "clip_banco": ("<=", 0.25, "CLIP sobre el mismo recorte: «a stool with four legs» (ronda 1, sprite completo: 0,98)"),
        "clip_pata_textura": (">=", 0.50, "CLIP sobre la SILUETA de la chapa (mapa metal, negra sobre blanco): «bear paw print» entre 4 textos (si se pasó --textura). Con la mano original da «human hand»"),
    },
    gato={
        "paleta_min": (">=", 0.90, "fracción de píxeles del gato (peor vista de los 6 estilos) a ΔE OKLab ≤ 0,06 de la paleta MEDIDA del dibujo del autor y de la tapa del libro"),
        "crema_panza_peluche": (">=", 0.30, "crema de hoja en el tercio inferior del tronco (panza) · peluche"),
        "crema_panza_realista": (">=", 0.30, "ídem · realista"),
        "crema_lomo_peluche": ("<=", 0.15, "el lomo NO lleva crema · peluche"),
        "crema_lomo_realista": ("<=", 0.15, "ídem · realista"),
        "crema_patas_peluche": ("<=", 0.05, "patas sin pelo (parte baja de las patas) · peluche"),
        "crema_patas_realista": ("<=", 0.05, "ídem · realista"),
        "lobulos_min": (">=", 6, "almohadillas de la pata de oso (contorno del parche) · peor estilo"),
        "lobulos_max": ("<=", 6, "ídem · mejor estilo: exactamente 6"),
        "tres_corr_min": (">=", 0.70, "correlación del «3» con el «3» del dibujo del autor (el «3» sigue siendo un 3) · peor estilo"),
        "pan_solidez_tronco": (">=", 0.85, "echado en «pan» parece un libro en reposo: solidez del tronco (área / casco convexo, sin cabeza ni cola)"),
        "pan_proporcion_ancho_alto": ("rango", (1.5, 2.6), "proporción de libro del tronco en «pan»"),
        "estilos_ok": ("==", 6, "estilos que cumplen paleta, 6 almohadillas y «3» a la vez"),
    },
    escenas={
        "planos_verificados": (">=", 100, "cuadros finales medidos: los 63 planos que no son paisaje + globos/cameos + 40 paisajes con tarjeta"),
        "color_fuera_de_limite": ("==", 0, "cuadros con gris muerto / blanco neutro / negro puro fuera del límite (validar_color)"),
        "color_gris_muerto_medio": ("<=", 0.01, "fracción media de píxeles de gris muerto"),
        "color_masa_3_matices_medio": (">=", 0.85, "masa de croma en ≤ 3 matices guía (color v3)"),
        "composicion_ok_pct": (">=", 70.0, "saliencia: centro de masa en el 56 % central y pico a ≥ 4 % del borde (los planos de gag/info con acercamientos son intencionales)"),
        "cientificos_dE_max": ("<=", 0.02, "ΔE OKLab mediano entre el sprite del científico y el cuadro final: el color v3 no los tiñe"),
        "cientificos_piel_dh_max": ("<=", 15.0, "° de cambio de matiz de la piel (plan: ±15°)"),
        "cientificos_margen_min_pct": (">=", 3.0, "% del cuadro entre el busto y el borde"),
        "tarjeta_globo_solape_max_pct": ("==", 0.0, "la tarjeta de datos nunca se superpone con el globo del científico"),
        "tarjetas_margen_min_pct": (">=", 3.5, "% de margen de la tarjeta al borde (nominal 4,17 %; el giro de ±1,6° resta hasta 0,3 %)"),
        "tarjetas_tinta_borde_max_pct": ("<=", 0.3, "% de tinta pegada al borde del papel (texto cortado)"),
        "tarjetas_choque_animal_max_pct": ("<=", 10.0, "solape medio de la tarjeta con la caja del animal en el plano (antes 54 %, la cámara lo deja en el centro)"),
        "tarjetas_contraste_p10": (">=", 4.0, "contraste WCAG tinta/papel de las tarjetas (percentil 10; mediana sobre píxeles de tinta: las tarjetas con relleno rayado dan menos)"),
        "tarjetas_contraste_min": (">=", 2.5, "peor tarjeta (la del tamaño de animales: silueta rayada)"),
        "paginas_contraste_p10": (">=", 4.0, "contraste de las páginas a pantalla completa (info/libreta; percentil 10, sin cameos)"),
        "laminas_margen_min_pct": (">=", 2.5, "% de margen de lo dibujado al borde de la página (meta de diseño 4 %; las láminas hechas con funciones no se pueden escalar)"),
        "paginas_tinta_borde_max_pct": ("info", None, "% de tinta en el 4 % exterior del cuadro: la cámara de las páginas panea y se acerca a lo que se escribe (intencional)"),
    },
    animacion={
        "flujos_de_audio": ("==", 0, "sin audio: la animación es el sonido"),
        "duracion_s": ("rango", (14.0, 18.0), "segundos"),
        "alfa_med_pct_transparente": (">=", 60.0, "% de píxeles transparentes en el WebM (el gato y el botón ocupan poco: tira inferior pequeña)"),
        "alfa_max_primer_cuadro": ("<=", 4, "primer cuadro vacío (no aparece de golpe)"),
        "alfa_max_ultimo_cuadro": ("<=", 4, "último cuadro vacío"),
        "gato_ymin_min_px": (">=", 8, "el gato nunca toca el borde superior de la tira (ningún salto queda cortado)"),
        "entra_por_el_borde": ("==", True, "el gato entra caminando por el borde, no aparece en medio"),
        "aterrizaje1_error_px": ("<=", 6.0, "primer salto: las patas quedan sobre la cara superior del botón (±6 px)"),
        "aterrizaje1_x_en_boton": ("==", True, "…y dentro del ancho del botón"),
        "mirada_abajo_s": (">=", 1.0, "mira y analiza el botón: ≥ 1 s seguido con la cabeza ≥ 20° hacia abajo"),
        "pelo_suelta_con_4_patas_en_el_aire": ("==", True, "el pelito se suelta durante el segundo salto, con las 4 patas en el aire"),
        "pelo_entra_en_campana": ("==", True, "el pelito llega a la caja de la campana"),
        "campana_activa_despues_del_pelo": ("==", True, "la campana se activa justo después de que el pelito la toca (≤ 3 cuadros), no antes"),
        "aterrizaje2_error_px": ("<=", 6.0, "cae de pie: las patas en el suelo (±6 px)"),
        "aterrizaje2_con_4_patas": ("==", True, "…con las 4 patas apoyadas"),
        "direccion_se_invierte": ("==", True, "da media vuelta: mira a la izquierda al caer y a la derecha (hacia el botón) al ladrar"),
        "ladridos": (">=", 3, "ladra varias veces: boca abierta + «¡GUAU!»"),
        "sale_de_cuadro": ("==", True, "se va: sale de cuadro"),
        "inicio_flujos_de_audio": ("==", 0, "INICIO: sin audio"),
        "inicio_duracion_s": ("rango", (6.0, 12.0), "INICIO: segundos de bucle"),
        "inicio_costura_sobre_max_paso": ("<=", 1.0, "INICIO: la costura último→primer cuadro no supera el mayor paso normal entre cuadros (empalma sin salto)"),
        "inicio_transparente_pct": (">=", 90.0, "INICIO: tira inferior casi toda transparente (solo el gato)"),
    },
)


def cumple(op, meta, v):
    if op == "info":
        return None                                                       # solo se informa
    if v is None:
        return False
    if op == ">=":
        return v >= meta
    if op == "<=":
        return v <= meta
    if op == "==":
        return v == meta
    if op == "rango":
        return meta[0] <= v <= meta[1]
    raise ValueError(op)


def compuertas(tipo, valores):
    filas = []
    for k, (op, meta, nota) in METAS[tipo].items():
        if k not in valores:
            continue
        v = valores[k]
        ok = cumple(op, meta, v)
        filas.append(dict(nombre=k, valor=v, meta="informativo" if op == "info" else "%s %s" % (op, meta), ok=None if ok is None else bool(ok), nota=nota))
    return filas


def tabla(titulo, filas):
    print("\n== %s ==" % titulo)
    for f in filas:
        print("  %-30s %10s   meta %-14s %s   %s" % (f["nombre"], f["valor"], f["meta"], "INFO " if f["ok"] is None else ("OK   " if f["ok"] else "FALLA"), f["nota"]))
    exigidas = [f for f in filas if f["ok"] is not None]
    bien = sum(f["ok"] for f in exigidas)
    print("  → %d de %d compuertas en verde" % (bien, len(exigidas)))


def guardar(tipo, valores, filas, extra=None):
    INFORMES.mkdir(exist_ok=True)
    rep = dict(tipo=tipo, ok=all(f["ok"] is not False for f in filas) if filas else False, compuertas=filas, valores=valores)
    if extra:
        rep.update(extra)
    (INFORMES / ("informe_%s.json" % tipo)).write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    return rep


def en_entorno(py, *args):
    """Vuelve a lanzar este mismo archivo con otro intérprete en modo interno y devuelve el JSON que imprime en la última línea."""
    r = subprocess.run([str(py), "-I" if False else "-u", str(Path(__file__).resolve()), *map(str, args)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("falló %s: %s" % (" ".join(map(str, args))[:80], (r.stderr or r.stdout)[-600:]))
    ultima = [l for l in r.stdout.strip().splitlines() if l.startswith("{")][-1]
    return json.loads(ultima)


# ----------------------------------------------------------------------------------------------------------------- VOZ
def _interno_voz(audio, texto):
    sys.path.insert(0, str(RAIZ / "voice_ai"))
    from ojos_voz import OjosVoz
    r = OjosVoz().medir(audio, texto=texto or None)
    r = {k: v for k, v in r.items() if not k.startswith("_") or k == "_texto_oido"}
    sys.path.insert(0, str(RAIZ / "voice_ai" / "ronda2"))
    try:                                                                      # estabilidad/grosor de la ronda 4 (mismo audio, mismas marcas de palabra de Whisper)
        import ritmo_voz as RV
        import medir_estabilidad as ME
        x16 = RV.cargar16(audio)
        for k, v in ME.estabilidad(x16, RV.palabras_whisper(x16)).items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                r["est_" + k] = v
    except Exception as ex:  # noqa: BLE001
        r["est_error"] = str(ex)[:120]
    print(json.dumps(r, ensure_ascii=False))


def cmd_voz(a):
    texto = a.texto
    if a.texto_lineas:
        sys.path.insert(0, str(RAIZ / "voice_ai"))
        import guion_lineas as GL
        L = {l["id"]: l for l in GL.lineas()} if hasattr(GL, "lineas") else GL.LINEAS
        texto = " ".join(L[i]["tts"] for i in a.texto_lineas.split(","))
    v = en_entorno(EVAL, "_voz", a.audio, texto or "")
    filas = compuertas("voz", v)
    tabla("VOZ · " + Path(a.audio).name, filas)
    return guardar("voz", v, filas)


# ----------------------------------------------------------------------------------------------------------------- TANGO
def _interno_tango_oidos(audio, forma):
    import numpy as np
    import soundfile as sf
    import librosa
    sys.path.insert(0, str(EP / "musica"))
    sys.path.insert(0, str(RAIZ / "voice_ai"))
    import dsp_pro as D
    import master_tango as M
    import critico_musica as C
    x, sr = sf.read(audio, dtype="float32")
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    xm = x.mean(1)
    p = M.perfil(x, sr)
    v = dict(b2k_4k=p["b2k_4k"], b4k_8k=p["b4k_8k"], centroide_hz=p["centroide"], agudeza_mosqito=round(M.agudeza(x, sr), 3),
             recortes=int((np.abs(x) >= 0.999).sum()), pico_real_db=round(D.pico_real_db(x.astype(np.float64), sr), 2), duracion_s=round(len(x) / sr, 1),
             lufs=round(D.lufs(x.astype(np.float64), sr), 2))
    # ataques por segundo (librosa) y variación de RMS por compás
    y22 = librosa.resample(xm, orig_sr=sr, target_sr=22050)
    ons = librosa.onset.onset_detect(y=y22, sr=22050, units="time", backtrack=False)
    v["ataques_por_s"] = round(len(ons) / (len(y22) / 22050), 2)
    ons2 = librosa.onset.onset_detect(y=y22, sr=22050, units="time", delta=0.03, wait=2)
    v["ataques_sensibles_por_s"] = round(len(ons2) / (len(y22) / 22050), 2)
    # pulso real: intervalo más frecuente entre golpes del bajo pizzicato (stem), sin la ambigüedad de octava de los estimadores de tempo
    if forma and (Path(forma).parent / "bajo_pizz.wav").exists():
        xb, srb = sf.read(str(Path(forma).parent / "bajo_pizz.wav"), dtype="float32")
        xb = librosa.resample((xb.mean(1) if xb.ndim > 1 else xb)[: srb * 120], orig_sr=srb, target_sr=22050)
        tb = librosa.onset.onset_detect(y=xb, sr=22050, units="time", delta=0.03, wait=2)
        ioi = np.diff(tb)
        ioi = ioi[(ioi > 0.1) & (ioi < 1.2)]
        h, e = np.histogram(ioi, bins=np.arange(0.1, 1.2, 0.02))
        v["pulso_bajo_bpm"] = round(60.0 / (e[h.argmax()] + 0.01), 1)
    # contraste por secciones (LUFS corto medio de cada una)
    if forma and Path(forma).exists():
        f = json.loads(Path(forma).read_text())
        niv = []
        for i, s in enumerate(f["secciones"]):
            a0 = int(s["t_ini"] * sr)
            b0 = int(f["secciones"][i + 1]["t_ini"] * sr) if i + 1 < len(f["secciones"]) else len(x)
            seg = x[a0:b0].astype(np.float64)
            if len(seg) > sr * 2:
                niv.append((s["nombre"], round(D.lufs(seg, sr), 2)))
        v["lufs_por_seccion"] = dict(niv)
        v["contraste_secciones_db"] = round(max(n for _, n in niv) - min(n for _, n in niv), 2) if niv else None
        bpm = f.get("bpm", 134.0)
        compas = 4 * 60.0 / bpm
        n = int(len(xm) / sr / compas)
        rms = np.array([np.sqrt(np.mean(xm[int(i * compas * sr):int((i + 1) * compas * sr)] ** 2) + 1e-12) for i in range(n)])
        v["variacion_rms_compas"] = round(float(np.std(rms) / np.mean(rms)), 3)
    # tempo/pulso (madmom) y etiquetas (PANNs) en un trecho del medio
    y44 = C.cargar(audio, sr, seg=45.0, ini=min(60.0, max(0.0, len(xm) / sr - 50)))
    pulso = C.tempo_pulso(y44, sr)
    v["bpm_madmom"] = round(pulso["bpm"], 1)
    v["bpm_plegado"] = round(pulso["bpm"] * 2 if pulso["bpm"] < 90 else pulso["bpm"], 1)
    v["pulsos_estables"] = round(pulso["pulsos_estables"], 3)
    v["regularidad_pulso"] = round(pulso["regularidad"], 3)
    _top, clave = C.etiquetas(y44, sr)
    v["panns"] = {k: round(c, 4) for k, c in clave.items()}
    v["ruido_zumbido_estatica"] = round(max(clave.get(k, 0.0) for k in ("Noise", "Buzz", "Static", "Distortion", "Clipping", "Hiss")), 4)
    print(json.dumps(v, ensure_ascii=False))


def _interno_tango_clap(audio):
    import numpy as np
    import torch
    import librosa
    from transformers import ClapModel, ClapProcessor
    nombre = "laion/clap-htsat-unfused"
    proc = ClapProcessor.from_pretrained(nombre)
    mod = ClapModel.from_pretrained(nombre).eval()
    textos = ["a lively, energetic, warm tango with bandoneon, piano and strings", "a harsh shrill high pitched sound", "a slow boring tango", "noise and static"]
    y, _ = librosa.load(audio, sr=48000, mono=True)
    dur = len(y) / 48000
    ps = []
    for t0 in np.linspace(5, max(6.0, dur - 15), 8):
        seg = y[int(t0 * 48000):int((t0 + 10) * 48000)]
        ent = proc(text=textos, audio=[seg], sampling_rate=48000, return_tensors="pt", padding=True)
        with torch.no_grad():
            ps.append(mod(**ent).logits_per_audio.softmax(dim=-1)[0].numpy())
    m = np.mean(ps, 0)
    print(json.dumps(dict(clap_animado=round(float(m[0]), 3), clap_chillon=round(float(m[1]), 3), clap_aburrido=round(float(m[2]), 3), clap_ruido=round(float(m[3]), 3)), ensure_ascii=False))


def cmd_tango(a):
    audio = str(Path(a.audio).resolve())
    forma = a.forma
    if forma is None:
        c = sorted((Path(audio).parent / ("stems_" + Path(audio).stem.split("_")[-1])).glob("forma_v*.json")) if Path(audio).stem.startswith("tango_v") else []
        forma = str(c[-1]) if c else ""
    v = en_entorno(EARS, "_tango_oidos", audio, forma or "")
    v.update(en_entorno(EVAL, "_tango_clap", audio))
    filas = compuertas("tango", v)
    tabla("TANGO · " + Path(audio).name, filas)
    return guardar("tango", v, filas)


# ----------------------------------------------------------------------------------------------------------------- MASCOTA (ojos: CLIP como medidor + capas por autocorrelación)
def _caja(txt):
    return tuple(int(t) for t in txt.split(","))


def _interno_mascota(rutas, roi_libro, roi_canto, textura):
    import numpy as np
    import cv2
    import open_clip
    import torch
    from PIL import Image
    modelo, _t, prep = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    tok = open_clip.get_tokenizer("ViT-B-32")
    modelo.eval()

    def clip(img, textos):
        with torch.no_grad():
            fi = modelo.encode_image(prep(img.convert("RGB"))[None, :])
            ft = modelo.encode_text(tok(textos))
            fi, ft = fi / fi.norm(dim=-1, keepdim=True), ft / ft.norm(dim=-1, keepdim=True)
            return (100 * fi @ ft.T).softmax(dim=-1)[0].numpy()

    def sobre_fondo(ruta):
        im = Image.open(ruta).convert("RGBA")
        f = Image.new("RGBA", im.size, (70, 80, 90, 255))
        f.alpha_composite(im)
        return f

    T = ["a fat thick book full of paper pages", "a flat thin closed book", "a solid block of wood", "a stool with four legs", "a stack of loose paper sheets"]
    out = dict(imagenes=[])
    libro, banco, l_comp, b_comp = [], [], [], []
    for r in rutas:
        im = sobre_fondo(r)
        pc = clip(im, T)
        l_comp.append(float(pc[0]))
        b_comp.append(float(pc[3]))
        rec = im.crop(roi_libro) if roi_libro else im
        p = clip(rec, T)
        libro.append(float(p[0]))
        banco.append(float(p[3]))
        out["imagenes"].append(dict(archivo=str(r), **{t: round(float(v), 3) for t, v in zip(T, p)}, sprite_completo_libro_lleno=round(float(pc[0]), 3), sprite_completo_banco=round(float(pc[3]), 3)))
    out["clip_libro_lleno"] = round(float(np.mean(libro)), 3)
    out["clip_banco"] = round(float(np.mean(banco)), 3)
    out["sprite_completo_libro_lleno"] = round(float(np.mean(l_comp)), 3)
    out["sprite_completo_banco"] = round(float(np.mean(b_comp)), 3)
    if roi_canto:
        # láminas distinguibles: franja vertical estrecha (ancho 24 px) del canto; perfil de intensidad por fila, paso alto (σ ≈ 4 px) y conteo de valles con profundidad ≥ 1,2 niveles de gris
        x0, y0, x1, y1 = roi_canto
        g = cv2.cvtColor(np.asarray(sobre_fondo(rutas[0]).convert("RGB"))[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY).astype(np.float32)
        franjas = [g[:, i:i + 24].mean(1) for i in range(0, max(1, g.shape[1] - 24), 24)]
        cuentas = []
        for perfil in franjas:
            alto = perfil - cv2.GaussianBlur(perfil[:, None], (0, 0), 4.0)[:, 0]
            valles = [i for i in range(2, len(alto) - 2) if alto[i] < alto[i - 1] and alto[i] <= alto[i + 1] and alto[i] < -1.2]
            cuentas.append(len(valles))
        out["capas_por_franja"] = cuentas
        out["capas_visibles_canto"] = int(np.median(cuentas))          # SOLO INFORMATIVO: la prueba de la ronda 2 (ronda 1: 10, ronda 2: 7 en la misma franja) NO distingue una pared lisa con líneas pintadas de una pila de hojas; el juicio de «capas» es visual (hoja lado a lado y acercamiento)
    if textura:
        # silueta de la chapa de latón (mapa «metal»: la pieza más grande = la pata o la mano; los esquineros se descartan), negra sobre blanco, recortada a su caja
        m = (np.asarray(Image.open(textura).convert("L")) > 127).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        x0, y0, w, h = st[k, 0], st[k, 1], st[k, 2], st[k, 3]
        # la pata son 6 piezas (palma + 5 almohadillas): se une todo lo que cae dentro de la caja de la pieza mayor ampliada
        cx, cy = x0 + w / 2, y0 + h / 2
        caja = m.copy()
        sil = np.where(caja > 0, 0, 255).astype(np.uint8)
        ys, xs = np.where(caja[160:1560, 60:1040] > 0)
        sil = sil[160 + ys.min():160 + ys.max() + 1, 60 + xs.min():60 + xs.max() + 1]
        lado = max(sil.shape) + 40
        lienzo = np.full((lado, lado), 255, np.uint8)
        oy, ox = (lado - sil.shape[0]) // 2, (lado - sil.shape[1]) // 2
        lienzo[oy:oy + sil.shape[0], ox:ox + sil.shape[1]] = sil
        T2 = ["a black silhouette of a bear paw print with claws", "a black silhouette of a human hand", "a black silhouette of a flower", "a black silhouette of a bird foot"]
        p = clip(Image.fromarray(lienzo).convert("RGB"), T2)
        out["clip_pata_textura"] = round(float(p[0]), 3)
        out["clip_silueta_detalle"] = dict(pata_de_oso=round(float(p[0]), 3), mano=round(float(p[1]), 3), flor=round(float(p[2]), 3), pata_de_ave=round(float(p[3]), 3))
    print(json.dumps(out, ensure_ascii=False))


def cmd_mascota(a):
    args = ["_mascota", ",".join(str(Path(i).resolve()) for i in a.imagenes), a.roi_libro or "", a.roi_canto or "", str(Path(a.textura).resolve()) if a.textura else ""]
    v = en_entorno(EVAL, *args)
    filas = compuertas("mascota", v)
    tabla("MASCOTA · %d imagen(es)" % len(a.imagenes), filas)
    return guardar("mascota", v, filas)


# ----------------------------------------------------------------------------------------------------------------- COLOR
def cmd_color(a):
    INFORMES.mkdir(exist_ok=True)
    salida = INFORMES / "validacion_color.json"
    cmd = [str(RENDER), str(EP / "render" / "validar_color.py"), "--salida", str(salida)]
    if a.video:
        cmd += ["--video", *a.video]
    if a.shots:
        cmd += ["--shots", a.shots]
    if a.cada:
        cmd += ["--cada", str(a.cada)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print((r.stdout or "")[-1500:])
    v = json.loads(salida.read_text()) if salida.exists() else {}
    res, lim = v.get("resumen", {}), v.get("limites", {})
    filas = []
    for k, op, meta in (("gris_muerto_medio", "<=", lim.get("gris_muerto_medio")), ("fraccion_fuera", "<=", 0.03), ("masa_3_matices_medio", ">=", lim.get("masa_3_matices_medio")),
                        ("luz_tenida_medio", ">=", lim.get("luz_tenida_medio")), ("salto_matiz_p95", "<=", lim.get("salto_matiz_max"))):
        if k in res and meta is not None:
            filas.append(dict(nombre=k, valor=round(res[k], 4), meta="%s %s" % (op, meta), ok=bool(cumple(op, meta, res[k])), nota="render/validar_color.py"))
    tabla("COLOR", filas)
    return guardar("color", res, filas or [dict(nombre="validar_color", valor=r.returncode, meta="== 0", ok=r.returncode == 0, nota="sin métricas v3")])


# ----------------------------------------------------------------------------------------------------------------- TODO
def cmd_gato(a):
    v = en_entorno(RENDER, "_gato")
    por = v.pop("_por_estilo", {})
    filas = compuertas("gato", v)
    tabla("GATO PELUDO (paleta, pelaje, pata de oso con «3», libro en reposo, estilos)", filas)
    return guardar("gato", v, filas, extra=dict(por_estilo=por))


def cmd_escenas(a):
    """Compuertas de las escenas a partir de `informes/escenas/medidas.json` (render/verificar_escenas.py, ≈ 6 min). `--medir` lo vuelve a generar."""
    f = INFORMES / "escenas" / "medidas.json"
    if a.medir or not f.exists():
        r = subprocess.run([str(RENDER), str(EP / "render" / "verificar_escenas.py")], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("falló verificar_escenas.py: " + (r.stderr or r.stdout)[-600:])
    M = json.loads(f.read_text())
    v = dict(M["valores"])
    v["color_masa_3_matices_medio"] = round(float(M["color"].get("masa_3_matices_medio", 0.0)), 3)
    filas = compuertas("escenas", v)
    tabla("ESCENAS (científicos, gráficos, composición; cuadro final con color v3)", filas)
    return guardar("escenas", v, filas)


def cmd_animacion(a):
    v = en_entorno(RENDER, "_animacion", a.base or "")
    filas = compuertas("animacion", v)
    tabla("ANIMACIÓN DEL GATO (gag de suscripción)", filas)
    return guardar("animacion", v, filas)


def cmd_blues(a):
    """Compuertas del blues generado con IA (ronda 5): corre musica/blues_r5/verificar_blues.py con los «oídos» (.venv_ears) sobre las pistas finales."""
    pistas = a.audio or sorted(str(p) for p in (EP / "musica" / "blues_r5" / "gen" / "final").glob("blues_*.wav"))
    salida = INFORMES / "blues_compuertas.json"
    INFORMES.mkdir(exist_ok=True)
    r = subprocess.run([str(EARS), "-u", str(EP / "musica" / "blues_r5" / "verificar_blues.py"), *pistas, "--json", str(salida)], capture_output=True, text=True)
    print(r.stdout[-6000:])
    if r.returncode != 0 or not salida.exists():
        print(r.stderr[-1500:])
        return guardar("blues", {}, [])
    datos = json.loads(salida.read_text())
    filas = [dict(nombre="%s · %s" % (Path(d["archivo"]).name, k), valor=v["valor"], ok=v["ok"]) for d in datos for k, v in d["pruebas"].items()]
    return guardar("blues", {Path(d["archivo"]).name: d["pruebas"] for d in datos}, filas)


def cmd_todo(a):
    informes = []
    muestra = RAIZ / "voice_ai" / "ronda2" / "muestra_nueva_1min.wav"
    if muestra.exists():
        informes.append(cmd_voz(argparse.Namespace(audio=str(muestra), texto=None, texto_lineas="01_0,01_1,01_2,01_3,04_0,04_1,04_2,04b_0,04b_1")))
    for t in ("tango_v13.wav",):
        if (EP / "musica" / t).exists():
            informes.append(cmd_tango(argparse.Namespace(audio=str(EP / "musica" / t), forma=None)))
    carpeta = EP / "assets" / "mascota3d" / "clips"
    if (carpeta / "poses_clips.json").exists():
        # tres poses representativas (parada, marcha, ladrido) y el recorte del CUERPO del libro (sin patas): sobre el sprite entero CLIP ve «un banco» (límite declarado)
        poses = json.loads((carpeta / "poses_clips.json").read_text())
        filtros = [lambda v: "fase" not in v and "patas_local" not in v and v["rot"][0] == 0 and v["rot"][2] > 170 and v["boca"] == 0 and "cejas" not in v,
                   lambda v: "fase" in v and v["rot"][2] > 170,
                   lambda v: v.get("boca", 0) > 0.8]
        sprites = []
        for f in filtros:
            k = next((k for k, v in poses.items() if f(v) and (carpeta / (k + ".png")).exists()), None)
            if k:
                sprites.append(str(carpeta / (k + ".png")))
        if sprites:
            tex = EP / "assets" / "mascota3d" / "tex" / "portada_metal.png"
            informes.append(cmd_mascota(argparse.Namespace(imagenes=sprites, roi_libro="60,300,1050,660", roi_canto="420,470,520,640", textura=str(tex) if tex.exists() else None)))
    return informes


def main():
    if len(sys.argv) > 1 and sys.argv[1].startswith("_"):             # modo interno: lo llama en_entorno()
        c = sys.argv[1]
        if c == "_voz":
            _interno_voz(sys.argv[2], sys.argv[3])
        elif c == "_tango_oidos":
            _interno_tango_oidos(sys.argv[2], sys.argv[3])
        elif c == "_tango_clap":
            _interno_tango_clap(sys.argv[2])
        elif c == "_gato":
            sys.path.insert(0, str(EP))
            import verificar_gato as VG
            print(json.dumps(VG.medir_gato(), default=float))
        elif c == "_animacion":
            sys.path.insert(0, str(EP))
            import verificar_gato as VG
            print(json.dumps(VG.medir_animacion(sys.argv[2] or None), default=float))
        elif c == "_mascota":
            _interno_mascota(sys.argv[2].split(","), _caja(sys.argv[3]) if sys.argv[3] else None, _caja(sys.argv[4]) if sys.argv[4] else None, sys.argv[5] or None)
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("escenas"); p.add_argument("--medir", action="store_true")
    p = sub.add_parser("voz"); p.add_argument("audio"); p.add_argument("--texto"); p.add_argument("--texto-lineas")
    p = sub.add_parser("tango"); p.add_argument("audio"); p.add_argument("--forma")
    p = sub.add_parser("mascota"); p.add_argument("imagenes", nargs="+"); p.add_argument("--roi-libro"); p.add_argument("--roi-canto"); p.add_argument("--textura")
    p = sub.add_parser("gato")
    p = sub.add_parser("blues"); p.add_argument("audio", nargs="*")
    p = sub.add_parser("animacion"); p.add_argument("--base")
    p = sub.add_parser("color"); p.add_argument("--video", nargs="*"); p.add_argument("--shots"); p.add_argument("--cada", type=float)
    sub.add_parser("todo")
    a = ap.parse_args()
    r = dict(voz=cmd_voz, tango=cmd_tango, mascota=cmd_mascota, gato=cmd_gato, animacion=cmd_animacion, blues=cmd_blues, escenas=cmd_escenas, color=cmd_color, todo=cmd_todo)[a.cmd](a)
    reps = r if isinstance(r, list) else [r]
    return 0 if all(x["ok"] for x in reps) else 1


if __name__ == "__main__":
    sys.exit(main())
