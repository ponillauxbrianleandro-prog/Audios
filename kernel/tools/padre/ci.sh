#!/bin/bash
# bash kernel/tools/padre/ci.sh [SHA]  → corridas de la rama para ese commit (por defecto el de origin), trabajos que NO están en verde, y etiqueta kernel-latest
R=ponillauxbrianleandro-prog/Audios; B=claude/sweet-knuth-32qz5u
RAIZ=$(git rev-parse --show-toplevel)
SHA=${1:-$(git -C "$RAIZ" rev-parse --short FETCH_HEAD 2>/dev/null || git -C "$RAIZ" rev-parse --short HEAD)}
date -u +"%H:%M:%S UTC | commit $SHA"
for r in $(gh api "repos/$R/actions/runs?branch=$B&per_page=10" --jq ".workflow_runs[] | select(.head_sha|startswith(\"$SHA\")) | .id"); do
  gh api "repos/$R/actions/runs/$r" --jq '"== \(.event) run \(.id): \(.status) \(.conclusion // "-") (creada \(.created_at[11:19]))"'
  gh api "repos/$R/actions/runs/$r/jobs?per_page=40" --jq '.jobs[] | select(.conclusion!="success") | "   \(.conclusion // .status)\t\(.name[0:78])\t\(.started_at[11:19])"' | awk -F'\t' '{printf "%-12s %s  %s\n",$1,$2,$3}'
  n=$(gh api "repos/$R/actions/runs/$r/jobs?per_page=40" --jq '[.jobs[]|select(.conclusion=="success")]|length'); t=$(gh api "repos/$R/actions/runs/$r/jobs?per_page=40" --jq '.jobs|length'); echo "   en verde: $n de $t trabajos"
done
echo "kernel-latest → $(gh api repos/$R/git/ref/tags/kernel-latest --jq .object.sha | cut -c1-7)"
