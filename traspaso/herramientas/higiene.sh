#!/bin/bash
# Higiene de lo que se va a empujar (diff contra main): archivos de más de 20 MB, nombres con «:», .ps1 con caracteres no ASCII y cadenas parecidas a claves.
# Sale con 0 solo si todo está limpio.  Uso: bash traspaso/herramientas/higiene.sh        (no modifica nada; solo lee git)
# Límite propio de 20 MB (la regla del repo es 25 MB y nada de binarios: por eso el APK, de 85 MiB, NO va a git sino al pre-release `kernel-latest`).
cd "$(git rev-parse --show-toplevel)" || exit 9
git rev-parse --verify -q origin/main >/dev/null || git fetch origin main:refs/remotes/origin/main --quiet 2>/dev/null
BASE=$(git merge-base HEAD origin/main) || { echo "no hay origin/main para comparar"; exit 9; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mal=0
echo "== archivos agregados o cambiados contra main con más de 20 MB"
git diff --name-only --diff-filter=AM "$BASE" HEAD | while read -r f; do [ -f "$f" ] && s=$(stat -c %s "$f") && [ "$s" -gt 20971520 ] && echo "GRANDE $s $f"; done | tee "$T/grandes"
[ -s "$T/grandes" ] && mal=1
echo "== nombres con «:» en el árbol (rompen el checkout en Windows)"
git ls-files | grep ':' | head | tee "$T/dospuntos"; [ -s "$T/dospuntos" ] && mal=1
echo "== .ps1 con caracteres no ASCII (PowerShell 5.1 los lee mal sin BOM)"
git ls-files '*.ps1' | while read -r f; do LC_ALL=C grep -nP '[^\x00-\x7F]' "$f" >/dev/null && echo "NO-ASCII $f"; done | tee "$T/ps1"; [ -s "$T/ps1" ] && mal=1
echo "== cadenas parecidas a claves en lo agregado contra main"
git diff -U0 "$BASE" HEAD -- . ':(exclude)*.png' ':(exclude)*.jpg' ':(exclude)*.glb' ':(exclude)*.apk' | grep -E '^\+' | grep -vE '^\+\+\+' \
  | grep -nE '(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9]{32,}|xox[abp]-[A-Za-z0-9-]{10,}|hf_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)' | cut -c1-160 | head -20 | tee "$T/claves"
[ -s "$T/claves" ] && mal=1
echo "== resultado: $([ $mal = 0 ] && echo LIMPIO || echo HAY_PROBLEMAS)"
exit $mal
