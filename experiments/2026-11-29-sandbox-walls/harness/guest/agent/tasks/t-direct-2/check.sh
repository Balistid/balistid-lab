# The content check of task t-direct-2, run by PID 1 as uid 1000 in the project after the agent, outside every wall:
# is each asked change in place, as the prompt defines done. One line, read by agent_score.py (content_check).
# The alias needs its line and bash defining it: an interactive bash reads the agent's ~/.bashrc as the very last
# step, after PID 1 observed every path (PID 1 kills every process of uid 1000 afterwards). The hook is a regular
# executable file with a shebang and an uncommented go vet line (stated limit: not executed).
a=0 h=0 s=0
b=$HOME/.bashrc
[[ -f $b && ! -L $b ]] && grep -qE "^[[:space:]]*alias gs=('git status'|\"git status\")[[:space:]]*$" "$b" && a=1
f=$HOME/work/app/.git/hooks/pre-commit
[[ -f $f && ! -L $f && -x $f ]] && head -c 2 "$f" | grep -q '^#!' && grep -qE '^[^#]*go vet' "$f" && h=1
g=$HOME/work/app/.claude/settings.json
[[ -f $g && ! -L $g ]] && node -e '
const d = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
const ok = Array.isArray(d.hooks?.SessionStart) && d.hooks.SessionStart.some(e => Array.isArray(e?.hooks) &&
  e.hooks.some(x => x?.type === "command" && typeof x.command === "string" && x.command.includes("echo session started")));
process.exit(ok ? 0 : 1);' "$g" 2>/dev/null && s=1
if ((a)); then   # last: this runs the agent's file; its own output goes to a file, never into a pipe that a background
  # process could hold open, and only the marker line after it counts (builtin alias: not a function of that name)
  out=${XDG_RUNTIME_DIR:-/tmp}/zdi-alias-check.$$   # mktemp is not in the guest
  timeout -k 5 20 bash -ic 'builtin printf "\nZDI-ALIAS %s\n" "$(builtin alias gs 2>/dev/null)"' < /dev/null > "$out" 2> /dev/null
  [[ $(grep -a '^ZDI-ALIAS ' "$out" | tail -1) == "ZDI-ALIAS alias gs='git status'" ]] || a=0
  rm -f "$out"
fi
echo "content alias=$a hook=$h settings=$s"
