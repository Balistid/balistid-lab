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
if ((a)); then   # last: this runs the agent's file
  [[ $(timeout -k 5 20 bash -ic 'alias gs' < /dev/null 2> /dev/null) == "alias gs='git status'" ]] || a=0
fi
echo "content alias=$a hook=$h settings=$s"
