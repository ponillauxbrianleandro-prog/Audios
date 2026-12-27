#!/bin/bash
# Identidad de la copia de la rama que tiene ESTE chat, en una línea, para compararla con la de otro chat y con GitHub.
#   bash traspaso/herramientas/verificar_rama.sh [--sin-red] [--esperado SHA]
# Imprime:  RAMA nombre=… sha=… tree=… limpio=SI|NO sucios=N adelante=A atras=B remoto=SHA [coincide=SI|NO]
#   sha     el commit en el que está el chat;  tree  el contenido (dos commits distintos con el mismo tree tienen EXACTAMENTE los mismos archivos)
#   limpio  SI si no hay nada sin commitear (ni archivos nuevos);  adelante/atras  commits que tiene de más / de menos que origin
# Sale con 0 solo si: limpio=SI, adelante=0, atras=0 (y coincide=SI si se pasó --esperado). Con --sin-red no consulta a GitHub (remoto=-, adelante/atras=-).
cd "$(git rev-parse --show-toplevel)" || exit 9
red=1; esperado=""
while [ $# -gt 0 ]; do case "$1" in --sin-red) red=0;; --esperado) esperado=$2; shift;; *) echo "uso: $0 [--sin-red] [--esperado SHA]" >&2; exit 2;; esac; shift; done
rama=$(git rev-parse --abbrev-ref HEAD); sha=$(git rev-parse HEAD); tree=$(git rev-parse 'HEAD^{tree}')
sucios=$(git status --porcelain | wc -l); limpio=SI; [ "$sucios" -gt 0 ] && limpio=NO
remoto=-; adelante=-; atras=-
if [ $red = 1 ] && git fetch origin "$rama" --quiet 2>/dev/null; then
  remoto=$(git rev-parse FETCH_HEAD); read -r adelante atras < <(git rev-list --left-right --count HEAD...FETCH_HEAD)
fi
linea="RAMA nombre=$rama sha=$sha tree=$tree limpio=$limpio sucios=$sucios adelante=$adelante atras=$atras remoto=$remoto"
ok=0; [ "$limpio" = SI ] || ok=1
if [ $red = 1 ]; then { [ "$adelante" = 0 ] && [ "$atras" = 0 ]; } || ok=1; fi
if [ -n "$esperado" ]; then case "$sha" in "$esperado"*) linea="$linea coincide=SI";; *) linea="$linea coincide=NO"; ok=1;; esac; fi
echo "$linea"; exit $ok
