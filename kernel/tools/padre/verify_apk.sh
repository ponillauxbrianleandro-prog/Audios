#!/bin/bash
# Verifica el APK publicado en kernel-latest SIN mandárselo a nadie: huella (sha256), tamaño, firma (v3, un firmante, certificado esperado), revisión de adentro y que no traiga cosas de más.
# Uso: SP=/carpeta/de/trabajo bash kernel/tools/padre/verify_apk.sh [COMMIT_FINAL]   (deja el APK en $SP/apk-dl/ y el resumen en $SP/apk-dl/; NO lo manda: el APK se manda una sola vez, al final del último mensaje, con SendUserFile)
set -uo pipefail
RAIZ=$(git rev-parse --show-toplevel)
SP=${SP:?definí SP con la carpeta de trabajo (el scratchpad de la sesión)}
OUT=$SP/apk-dl; mkdir -p "$OUT"
REPO=ponillauxbrianleandro-prog/Audios
EXPECT=d37036aed9af612ed59db75c1358e1049a8d80371f0314429d172fba545bfa70
PY=/opt/kernel-engine/venv/bin/python
# el release tiene que ser de ESE commit: la etiqueta kernel-latest se mueve con cada publicación (también la de una corrida reemplazada)
COMMIT_ESPERADO=$(git -C "$RAIZ" rev-parse "${1:-origin/claude/sweet-knuth-32qz5u}" 2>/dev/null)     # acepta un SHA corto: se expande al completo para compararlo con la etiqueta
TAG_SHA=$(gh api repos/$REPO/git/ref/tags/kernel-latest --jq .object.sha 2>/dev/null)
echo "commit esperado: ${COMMIT_ESPERADO:0:12} | etiqueta kernel-latest: ${TAG_SHA:0:12}"
[ -n "$COMMIT_ESPERADO" ] && [ "$TAG_SHA" = "$COMMIT_ESPERADO" ] && echo "OK  la etiqueta kernel-latest apunta al commit esperado" || echo "MAL la etiqueta kernel-latest NO apunta al commit esperado (no entregar)"
gh api repos/$REPO/releases/tags/kernel-latest > "$SP/kernel-latest.json" || { echo "no se pudo leer el release"; exit 2; }
read -r ID SIZE DIGEST < <($PY -I -c "
import json,sys
r=json.load(open('$SP/kernel-latest.json'))
a=[x for x in r['assets'] if x['name']=='kernel-android.apk'][0]
print(a['id'], a['size'], a.get('digest') or '-')
")
$PY -I -c "
import json
r=json.load(open('$SP/kernel-latest.json'))
print('release:', r['tag_name'], '| publicado:', r['published_at'], '| commit:', r.get('target_commitish'))
print('\n'.join(r['body'].splitlines()[:6]))
"
gh api -H "Accept: application/octet-stream" repos/$REPO/releases/assets/$ID > "$OUT/kernel-android.apk" || { echo "falló la descarga"; exit 3; }
GOT=$(sha256sum "$OUT/kernel-android.apk" | cut -d' ' -f1); GOTSIZE=$(stat -c %s "$OUT/kernel-android.apk")
echo "sha256 descargado: $GOT"; echo "tamaño descargado: $GOTSIZE (el release dice $SIZE)"; echo "digest del release: $DIGEST"
[ "$GOTSIZE" = "$SIZE" ] && echo "OK  tamaño igual al del release" || echo "MAL tamaño distinto"
[ "$DIGEST" = "sha256:$GOT" ] && echo "OK  huella igual a la que declara GitHub para el archivo" || echo "AVISO huella no comparable o distinta ($DIGEST)"
echo "--- firma"
apksigner verify --verbose --print-certs --min-sdk-version 29 "$OUT/kernel-android.apk" 2>&1 | head -12
apksigner verify --print-certs "$OUT/kernel-android.apk" 2>&1 | grep -i "SHA-256 digest" | grep -qi "$EXPECT" && echo "OK  certificado = $EXPECT (llave pública de depuración de Kernel)" || echo "MAL certificado distinto del esperado"
echo "--- adentro (apk_check.py; sin aapt2 local, los permisos y el manifiesto los mira el CI)"
$PY "$RAIZ"/kernel/packaging/apk_check.py "$OUT/kernel-android.apk" --apksigner /usr/bin/apksigner --expect-cert-sha256 $EXPECT --json-out "$OUT/apk_check.json" 2>&1 | tail -25
echo "--- cosas que NO deben viajar en el APK"
unzip -l "$OUT/kernel-android.apk" | grep -i -E "refs_usuario|fixtures|/tests/|\.kernel-style" | head -5 || true
N=$(unzip -l "$OUT/kernel-android.apk" | grep -c -i -E "refs_usuario|fixtures") ; echo "entradas con refs_usuario/fixtures en el zip externo: $N"
