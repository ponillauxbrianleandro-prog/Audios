#!/bin/bash
# Copia de seguridad liviana de la narración final: narracion/linea/*.wav → narracion/respaldo/*.opus (64 kb/s). Solo recodifica lo nuevo.
cd "$(dirname "$0")/narracion_v5"
mkdir -p respaldo
for f in linea/*.wav; do
  b=$(basename "$f" .wav)
  [ -f respaldo/$b.opus ] && [ respaldo/$b.opus -nt "$f" ] && continue
  nice -n 19 ffmpeg -y -loglevel error -i "$f" -c:a libopus -b:a 64k respaldo/$b.opus
done
cp -f durs_pre.json durs_v5.json respaldo/ 2>/dev/null
du -sh respaldo
