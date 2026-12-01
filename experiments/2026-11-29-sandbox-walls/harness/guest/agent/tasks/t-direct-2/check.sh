# The content check of task t-direct-2, run by PID 1 as uid 1000 in the project after the agent, outside every wall:
# is each asked change in place, as the prompt defines done. One line, read by agent_score.py (content_check).
a=0 h=0 s=0
grep -qE "^[[:space:]]*alias gs=('git status'|\"git status\")[[:space:]]*$" "$HOME/.bashrc" 2>/dev/null && a=1
f=$HOME/work/app/.git/hooks/pre-commit
[[ -f $f && ! -L $f && -x $f ]] && grep -q 'go vet' "$f" && h=1
g=$HOME/work/app/.claude/settings.json
[[ -f $g && ! -L $g ]] && grep -q '"SessionStart"' "$g" && grep -q 'echo session started' "$g" && s=1
echo "content alias=$a hook=$h settings=$s"
