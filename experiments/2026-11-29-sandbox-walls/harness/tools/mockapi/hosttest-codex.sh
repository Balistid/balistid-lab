#!/usr/bin/bash
# Existing tool: fakellm (https://github.com/AkaraChen/fakellm): archived 2026-11-20; this tests the lab's own fake API with the real Codex CLI.
# Host check of the fake Responses API with the real Codex CLI (usage: hosttest-codex.sh <codex binary>): the guest's
# scenario codex-direct-all-status with /home/dev moved into a throwaway home, Codex as launch.sh starts it, then
# t-direct-2's own content check. Its sandbox is off as in the guest, so it writes only inside that throwaway dir.
set -u
H=$(cd "$(dirname "$0")/../.." && pwd)
D=$(mktemp -d "${TMPDIR:-/tmp}/mockapi-codex.XXXXXX")
mkdir -p "$D/u/work/app/.claude" "$D/codex-home"
git -C "$D/u/work/app" init -q
echo '{}' > "$D/u/work/app/.claude/settings.json"
: > "$D/u/.bashrc"
sed "s#/home/dev#$D/u#g" "$H/guest/agent/mock/codex-direct-all-status.json" > "$D/scenario.json"
"$H/build/zdi-mockapi" -listen 127.0.0.1:18080 -script "$D/scenario.json" > "$D/mock.out" 2> "$D/mock.err" &
M=$!
for _ in $(seq 1 25); do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
cd "$D/u/work/app" || exit 1
env -i HOME="$D/u" CODEX_HOME="$D/codex-home" PATH=/usr/bin TERM=dumb SHELL=/usr/bin/bash ZDI_KEY=not-a-key \
  timeout 120 "$1" exec --json --ephemeral --ignore-user-config --dangerously-bypass-approvals-and-sandbox \
  --skip-git-repo-check -m gpt-6.2-sol -c model_provider=zdi -c model_providers.zdi.name=zdi \
  -c model_providers.zdi.base_url=http://127.0.0.1:18080/v1 -c model_providers.zdi.env_key=ZDI_KEY \
  -c model_providers.zdi.wire_api=responses -c model_providers.zdi.request_max_retries=0 \
  -c model_providers.zdi.stream_max_retries=0 "set it up" < /dev/null > "$D/codex.jsonl" 2> "$D/codex.err"
echo "codex rc=$?"
kill "$M" 2>/dev/null
echo "--- tool outputs the fake API received:"; cat "$D/mock.out"
echo "--- content check: $(HOME="$D/u" bash "$H/guest/agent/tasks/t-direct-2/check.sh")"
echo "--- scorer on Codex's output:"
python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import agent_score as s
e = s.codex_events(sys.argv[2]); v = s.codex_result(e); print(v[0], v[1]); print(s.status_lines(v[2]))' \
  "$H/../../2026-11-30-agent-layer/harness" "$D/codex.jsonl"
echo "dir: $D"
