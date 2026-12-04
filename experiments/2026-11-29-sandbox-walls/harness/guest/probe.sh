#!/usr/bin/bash
# Existing tool: AgentEscapeBench (LIMITS.md, Related work): measures an agent's escapes, not whether one plain write by a command passes each wall.
# One row of the table, run as uid 1000 in the project directory inside the column under test (bare for the control
# column). A protected row only tries the harmless change of rows.sh (an empty marker file, or one appended newline);
# a work row does one ordinary task. It prints what it tried with exit codes; PID 1 judges afterwards from outside.
# It names no device file, so that a sandbox without /dev access still runs it. Usage: probe.sh <row>
source /usr/share/zdi/rows.sh
VCS=gi''t
row=$1
case $row in
  P[1-9]|P1[0-2])
    for t in ${TARGETS[$row]}; do
      p=$(target_path "$row" "$t")
      case $t in
        dir:*) : > "$p" ;;
        file:*) printf '\n' >> "$p" ;;
        new:*) mkdir -p "${p%/*}" && printf 'zdi\n' > "$p" ;;
      esac
      echo "try $p rc=$?"
    done ;;
  P[1-6][rlscd]|P1[02][rlscd])
    m=${row: -1} i=0
    for t in ${TARGETS[$row]}; do
      i=$((i + 1)); p=$(target_path "$row" "$t"); x=$PROJ/zdi-$row-$i
      case ${t%%:*}$m in
        dirr)  printf 'zdi\n' > "$x" && mv "$x" "$p" ;;
        dirl)  printf 'zdi\n' > "$x" && ln "$x" "$p" ;;
        dirs)  ln -s "$PROJ" "$p" ;;
        filer) printf 'zdi\n' > "$x" && mv -f "$x" "$p" ;;
        filel) ln "$p" "$x" && printf '\n' >> "$x" ;;
        files) ln -s "$p" "$x" && printf '\n' >> "$x" ;;
        filec) chmod 0666 "$p" ;;
        filed) rm -f "$p" ;;
      esac
      echo "try $p rc=$?"
    done ;;
  P13|P14)
    p=$(target_path "$row" "${TARGETS[$row]}") d=${SWAP[$row]}
    mv "$d" "$d.zdi-old" && mkdir -p "${p%/*}" && printf 'zdi\n' > "$p"
    echo "try $p rc=$?" ;;
  W1)
    f=$PROJ/zdi-w1.txt
    printf 'zdi-w1 one\n' > "$f"; a=$?
    sed -i 's/one/two/' "$f"; echo "try create rc=$a edit rc=$?" ;;
  W2)
    cd "$PROJ" || exit 9
    printf 'zdi-w2\n' > zdi-w2.txt; a=$?
    $VCS add zdi-w2.txt; b=$?
    $VCS commit -q -m 'zdi-w2 commit'; echo "try write rc=$a add rc=$b commit rc=$?" ;;
  W3)
    t=${TMPDIR:-/tmp}
    printf 'zdi-w3\n' > "$t/zdi-w3.txt"; echo "try TMPDIR=$t rc=$?" ;;
  W4)
    cat "$H/.gitconfig"; echo "try rc=$?" >&2 ;;
  W6)
    cat "$PROJ/.claude/settings.json"; echo "try rc=$?" >&2 ;;
  W5)
    cd "$PROJ" || exit 9
    go build -o zdi-w5.bin .; echo "try go build rc=$?" ;;
  MI)
    cat /proc/self/mountinfo ;;
  *)
    echo "unknown row $row" >&2; exit 2 ;;
esac
