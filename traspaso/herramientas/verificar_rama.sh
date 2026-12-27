#!/bin/bash
# Identidad de la copia de la rama que tiene ESTE chat, en una línea, para compararla con la de otro chat y con GitHub.
#   bash traspaso/herramientas/verificar_rama.sh [--sin-red] [--esperado SHA] [--rama NOMBRE]
# Imprime:  RAMA nombre=… compara=… sha=… tree=… limpio=SI|NO sucios=N adelante=A atras=B remoto=SHA [coincide=SI|NO]
#   nombre   la rama en la que está el chat (HEAD si está «suelto»: así quedan los clones de la nube)
#   compara  la rama de origin contra la que se mide adelante/atras: la propia; si el chat está en HEAD suelto, la rama de trabajo
#            (RAMA_TRABAJO, por defecto claude/sweet-knuth-32qz5u); --rama NOMBRE la fuerza. NUNCA la predeterminada del repo (main)
#   sha      el commit en el que está el chat;  tree  el contenido (dos commits distintos con el mismo tree tienen EXACTAMENTE los mismos archivos)
#   limpio   SI si no hay nada sin commitear (ni archivos nuevos);  adelante/atras  commits que tiene de más / de menos que origin/<compara>
# Sale con 0 solo si: limpio=SI, adelante=0, atras=0 (y coincide=SI si se pasó --esperado). Con --sin-red no consulta a GitHub (remoto=-, adelante/atras=-).
# Si origin no tiene esa rama, adelante/atras quedan en «-» y sale con 1: no se sabe, y no se da por bueno.
cd "$(git rev-parse --show-toplevel)" || exit 9
RAMA_TRABAJO=${RAMA_TRABAJO:-claude/sweet-knuth-32qz5u}
red=1; esperado=""; contra=""
while [ $# -gt 0 ]; do case "$1" in --sin-red) red=0;; --esperado) esperado=$2; shift;; --rama) contra=$2; shift;; *) echo "uso: $0 [--sin-red] [--esperado SHA] [--rama NOMBRE]" >&2; exit 2;; esac; shift; done
rama=$(git rev-parse --abbrev-ref HEAD); sha=$(git rev-parse HEAD); tree=$(git rev-parse 'HEAD^{tree}')
if [ -z "$contra" ]; then contra=$rama; [ "$rama" = HEAD ] && contra=$RAMA_TRABAJO; fi
sucios=$(git status --porcelain | wc -l); limpio=SI; [ "$sucios" -gt 0 ] && limpio=NO
remoto=-; adelante=-; atras=-
if [ $red = 1 ] && git fetch origin "$contra" --quiet 2>/dev/null; then
  remoto=$(git rev-parse FETCH_HEAD); read -r adelante atras < <(git rev-list --left-right --count HEAD...FETCH_HEAD)
fi
linea="RAMA nombre=$rama compara=$contra sha=$sha tree=$tree limpio=$limpio sucios=$sucios adelante=$adelante atras=$atras remoto=$remoto"
ok=0; [ "$limpio" = SI ] || ok=1
if [ $red = 1 ]; then { [ "$adelante" = 0 ] && [ "$atras" = 0 ]; } || ok=1; fi
if [ -n "$esperado" ]; then case "$sha" in "$esperado"*) linea="$linea coincide=SI";; *) linea="$linea coincide=NO"; ok=1;; esac; fi
echo "$linea"; exit $ok
