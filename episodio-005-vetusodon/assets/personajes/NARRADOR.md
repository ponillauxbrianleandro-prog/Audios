# Narrador humano del canal (asset guardado — NO aparece en el documental del Vetusodon)

* **Rig:** `render/personajes/cientificos.py` → `PERSONAS["Narrador"]`; uso: `busto("Narrador", expr, fase, h_px, hab, espejo=False)`.
* **Rasgos:** hombre de unos 40, pelo castaño oscuro corto con raya, barba de tres días, buzo mostaza/ocre con capucha caída (paleta del libro: crema, ocre, púrpura-marrón).
* **Expresiones disponibles:** neutral · sonrisa · serio · concentrado · asombro · duda (hoja: `narrador_hoja.png`: neutral, sonrisa, concentrado, duda).
* **Voz asociada:** Kokoro `em_alex` → Seed-VC (F0, −3,5 semitonos), tono medio ≈ 99 Hz (`voice_ai/`, muestra aprobada `v4_grave_m35.mp3`).
* **Reposo:** el busto respira y parpadea con `fase` cíclica (~2,6 s); `hab` abre la boca al hablar.
