# Recovered voice (round 4): the owner's cloned narrator voice

Source: branch `ccr-c679ebb5-prvaud`, round 4. Only the voice pipeline was recovered (no documentary assets).

**What it is**: Chatterbox multilingual (MIT) clones the owner's own recording `ref_nueva/voz_referencia.mp3` (4 clean 8–12 s clips listed in
`ronda2/refs/refs.json`), one call per *sentence* (finished with a comma to avoid the sad end-of-sentence F0 fall), then a PSOLA montage
(`ronda4/montar.py` + `voz_fx.py`): 7.0 syl/s articulation, F0 declination removed, internal pauses ≤ 0.14 s, ±3 dB levelling, lognormal pauses
between sentences, light thickening (+3 dB @ 200 Hz). Result = thicker narrator voice, human/fast/energetic, no sad falls, no "hiccups".
`ronda4/seleccionar_v2.py` picks the best take per line with hard filters (speaker similarity ≥ 0.72, WER ≤ 0.25, final fall ≥ −2 st, cuts ≤ 45/min, 5.6–8.4 syl/s).

**Truth to compare against**: `ronda4/muestra_v2.mp3` (+ `_informe.json`), `ronda4/demo_efectos.mp3` (slow / fast / low / aside / tender / whisper).

**Install** (one command): `bash tools/bootstrap.sh voice` → `voice_ai/.venv_tts2` (Chatterbox, Python 3.11, torch 2.6 CPU) and `voice_ai/.venv_eval`
(ECAPA, DNSMOS, Whisper, Praat, WORLD, pedalboard, torchcrepe; `.venv_fx` is a symlink to it).

**Verify** (CPU, ~15 min, first run downloads the model): `bash voice_ai/verify_voice.sh [lines]` → regenerates lines 01_0, 04_0, 04b_0 and compares with the saved sample.
Last run (2026-12-10): similarity 0.78/0.78/0.83 vs saved 0.79/0.78/0.83, WER 0.00/0.39/0.00 vs saved 0.00/0.39/0.08 (04_0 = Greek/Zulu names Whisper cannot spell: known limit), final fall −0.5/+0.3/−0.9 st → PASS.

**Use for a new script**: write lines as `## <scene> · title` + `V: [mark] text` (marks: pausa, pausa larga, lento, rápido, grave, aparte, suspiro, energía, ironía, ternura), set
`GUION_MD=<file>` (default `guion_muestra.md`), then `gen_cb_v2.py` → `montar.py` → `seleccionar_v2.py` as in `verify_voice.sh`. Respellings for names live in `pronunciacion.json`.
Notes: ≈ 1–1.5 min of CPU per sentence per seed; do not run it together with heavy renders (RAM). The cat video of the first session has no voice.
