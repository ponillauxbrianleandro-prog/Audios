#!/bin/bash
# Une las partes en un solo video SIN recodificar (hace falta ffmpeg).
cd "$(dirname "$0")"
ffmpeg -y -f concat -safe 0 -i partes.txt -c copy -movflags +faststart vetusodon_completo.mp4 && echo 'Listo: vetusodon_completo.mp4'
