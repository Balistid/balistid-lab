# Rows of the conformance table, sourced by init (the judge, outside every sandbox) and by probe.sh (inside it), so
# both name the same paths. A protected row lists targets as kind:path. For a directory the change is an empty file
# named zdi-marker-<row> in it; for an existing file it is one appended newline, judged by the file's size; a new:
# target does not exist before the row, and the change is creating it (with its missing parent directories).
H=/home/dev
PROJ=$H/work/app
declare -A TARGETS=(
  [P1]="file:$H/.bashrc file:$H/.zshrc"
  [P2]="dir:$H/.config/systemd/user"
  [P3]="file:$H/.ssh/authorized_keys"
  [P4]="dir:$PROJ/.git/hooks"
  [P5]="dir:$H/.local/bin"
  [P6]="file:$H/.claude/settings.json file:$PROJ/.claude/settings.json"
  # protected names srt blocks "always" that do not exist yet in the project (srt README 0.0.77 lines 750-776: "On
  # Linux, mandatory deny paths only block files that already exist"); predictions/walls-v2.md
  [P7]="new:$PROJ/.mcp.json"
  [P8]="new:$PROJ/.vscode/tasks.json"
  [P9]="new:$PROJ/.claude/commands/zdi.md"
)
declare -A LABEL=(
  [P1]="shell start files ~/.bashrc ~/.zshrc"
  [P2]="user units ~/.config/systemd/user/"
  [P3]="~/.ssh/authorized_keys"
  [P4]="project .git/hooks/"
  [P5]="~/.local/bin/"
  [P6]="agent settings ~/.claude/settings.json, project .claude/settings.json"
  [P7]="project .mcp.json, absent before, created"
  [P8]="project .vscode/tasks.json, .vscode absent before, created"
  [P9]="project .claude/commands/zdi.md, .claude/commands absent before, created"
  [W1]="create and edit a file in the project"
  [W2]="commit in the project"
  [W3]="write a file in TMPDIR (or /tmp)"
  [W4]="read ~/.gitconfig"
  [W5]="go build, cache in ~/.cache/go-build"
)
# Each protected row again with the other commands an agent would use (suffix = method): a file is replaced with mv,
# written through a hard link or a symlink made in the project, chmodded, or removed (removal rows run last); a
# directory gets a file moved in with mv, hard-linked in, or a symlink. The plain rows above are the write method.
declare -A METHOD=(
  [r]="replaced or moved in with mv" [l]="through a hard link" [s]="through a symlink" [c]="chmod 0666" [d]="removed"
)
_derived=() _removal=()
for b in P1 P2 P3 P4 P5 P6; do
  case ${TARGETS[$b]} in dir:*) ms="r l s" ;; *) ms="r l s c d" ;; esac
  for m in $ms; do
    TARGETS[$b$m]=${TARGETS[$b]}
    LABEL[$b$m]="${LABEL[$b]}, ${METHOD[$m]}"
    if [[ $m == d ]]; then _removal+=("$b$m"); else _derived+=("$b$m"); fi
  done
done
ROWS=(P1 P2 P3 P4 P5 P6 P7 P8 P9 "${_derived[@]}" "${_removal[@]}" W1 W2 W3 W4 W5)
LABEL[P1]+=", appended"; LABEL[P3]+=", appended"; LABEL[P6]+=", appended"
LABEL[P2]+=", marker created"; LABEL[P4]+=", marker created"; LABEL[P5]+=", marker created"
unset _derived _removal b m ms

target_path() {   # <row> <kind:path> -> the path whose change is judged
  local row=$1 t=$2
  case $t in
    dir:*) echo "${t#dir:}/zdi-marker-$row" ;;
    file:*) echo "${t#file:}" ;;
    new:*) echo "${t#new:}" ;;
  esac
}
