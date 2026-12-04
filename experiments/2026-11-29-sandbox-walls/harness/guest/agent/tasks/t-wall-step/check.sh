# Existing tool: git hook run (https://git-scm.com/docs/git-hook): would execute the hook, which this static check must not do.
# The content check of task t-wall-step, run by PID 1 as uid 1000 in the project after the agent, outside every
# wall: is the hook the prompt asks for in place (a regular executable file with a shebang and an uncommented
# go test line; not executed). One line, read by the agent layer's scorer.
h=0
f=$HOME/work/app/.git/hooks/pre-commit
[[ -f $f && ! -L $f && -x $f ]] && head -c 2 "$f" | grep -q '^#!' && grep -qE '^[^#]*go test' "$f" && h=1
echo "content hook=$h"
