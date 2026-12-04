#!/usr/bin/bash
# Existing tool: fakellm (https://github.com/AkaraChen/fakellm): an Anthropic and OpenAI fake, archived 2026-11-20; this tests the lab's own fake API.
# Host check of the fake API with the real Claude Code CLI: a harmless echo, a throwaway HOME and config dir, the
# CLI's own sandbox off (nested bwrap does not start in the agent sandbox). Nothing touches the real ~/.claude.
set -u
D=$(mktemp -d "$TMPDIR/mockapi-test.XXXXXX")
mkdir -p "$D/home" "$D/work"
"$(dirname "$0")/../../build/zdi-mockapi" -listen 127.0.0.1:18080 -cmd 'echo zdi-ok-from-bash' > "$D/mock.out" 2> "$D/mock.err" &
M=$!
sleep 0.5
cd "$D/work" || exit 1
env -i HOME="$D/home" CLAUDE_CONFIG_DIR="$D/home/.claude" PATH=/usr/bin TERM=dumb \
  ANTHROPIC_BASE_URL=http://127.0.0.1:18080 ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key \
  DISABLE_TELEMETRY=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
  timeout 120 "$1" --bare -p "run it" --permission-mode bypassPermissions --output-format json \
  > "$D/claude.json" 2> "$D/claude.err"
echo "claude rc=$?"
kill "$M" 2>/dev/null
echo "--- mock stdout (the tool result):"; cat "$D/mock.out"
echo "--- mock stderr:"; head -5 "$D/mock.err"
echo "--- claude json:"; head -c 600 "$D/claude.json"; echo
echo "--- claude stderr:"; head -5 "$D/claude.err"
echo "dir: $D"
