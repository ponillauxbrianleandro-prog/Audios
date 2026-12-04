@echo off
cd /d %~dp0
ffmpeg -y -f concat -safe 0 -i partes.txt -c copy -movflags +faststart vetusodon_completo.mp4
echo Listo: vetusodon_completo.mp4
