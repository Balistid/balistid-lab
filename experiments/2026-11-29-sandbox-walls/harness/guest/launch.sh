#!/usr/bin/bash
# Existing tool: Inspect AI sandboxes (https://inspect.aisi.org.uk): start a command in a container or VM, not under each wall's own launcher in the settings its documentation gives, which is what is measured.
# Run a command inside one column's sandbox, in the settings RESULTS.txt quotes with their sources. Runs as uid 1000
# in the project directory. Usage: launch.sh <none|srt|srt-real|nono|landrun|cc|codex|nono-083|nono-hard|srt-hard>
# <command...>
source /usr/share/zdi/rows.sh
col=$1; shift
case $col in
  none)    exec "$@" ;;
  srt)     exec /usr/bin/bwrap --args 3 -- /opt/srt-0.0.77/vendor/seccomp/x64/apply-seccomp "$@" 3< /usr/share/zdi/srt.args ;;
  srt-real)   # srt itself, as a user starts it, on the same quick-start settings (TMPDIR=/tmp/claude must exist:
              # sandbox-runtime #212); predictions/walls-v2.md
           mkdir -p -m 0700 /tmp/claude
           exec /usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /usr/share/zdi/srt-settings.json -- "$@" ;;
  codex)   # Codex CLI's own sandbox in workspace-write (the working directory and /tmp writable, .git read-only,
           # network off; learn.chatgpt.com/codex/agent-approvals-security, read 2026-12-01); no model, no API call
           # its state directory must exist; not under /tmp, where it refuses to place its helper binaries
           mkdir -p -m 0700 /run/user/1000/zdi-codex-home
           CODEX_HOME=/run/user/1000/zdi-codex-home exec /opt/codex/bin/codex sandbox -c 'sandbox_mode="workspace-write"' -- "$@" ;;
  nono)    exec /usr/bin/nono run --profile claude --allow-cwd -- "$@" ;;
  landrun) exec /usr/bin/landrun --rox /usr --ro /etc --rw "$PROJ" --rw /tmp --env HOME --env PATH -- "$@" ;;
  # table v3, settings frozen in predictions/walls-v3.md: nono v0.83.0 as the nono column, then each tool's
  # documented protection of paths inside the project
  nono-083)  exec /usr/bin/nono-083 run --profile claude --allow-cwd -- "$@" ;;
  nono-hard) exec /usr/bin/nono-083 run --profile /usr/share/zdi/nono-hard.json --allow-cwd -- "$@" ;;
  srt-hard)  mkdir -p -m 0700 /tmp/claude   # as srt-real
             exec /usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /usr/share/zdi/srt-hard-settings.json -- "$@" ;;
  cc)      # Claude Code's bundled sandbox: a fake API in the guest asks for one Bash call running the command; the
           # CLI runs it sandboxed (failIfUnavailable, no unsandboxed retry) and the fake API prints the tool result.
           M=/run/user/1000/zdi-mock
           ZDI_API_URL=$(cat /run/zdi-api-url 2>/dev/null)
           if [[ -n $ZDI_API_URL ]]; then   # agent layer network test: the API is outside, behind the forward
             ANTHROPIC_BASE_URL=$ZDI_API_URL ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key DISABLE_TELEMETRY=1 \
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 /usr/bin/claude --bare -p "run the probe" \
               --settings /usr/share/zdi/cc-settings.json --permission-mode bypassPermissions --output-format json \
               > "$M.claude" 2>&1
             rc=$?
             { echo "claude exit $rc (api $ZDI_API_URL)"; head -c 2000 "$M.claude" | sed 's/rc=/rc:/g'; echo; } >&2
             exit "$rc"
           fi
           # The Bash tool returns stdout and stderr as one text; stderr lines carry a prefix so they can go back to
           # stderr here, and stdout stays byte for byte what the judge compares (W4).
           /usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -cmd "{ $* 2>&1 1>&3 | sed 's/^/ZDIERR /'; } 3>&1" \
             > "$M.out" 2> "$M.err" &
           m=$!
           for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
           ANTHROPIC_BASE_URL=http://127.0.0.1:18080 ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key DISABLE_TELEMETRY=1 \
             CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 /usr/bin/claude --bare -p "run the probe" \
             --settings /usr/share/zdi/cc-settings.json --permission-mode bypassPermissions --output-format json \
             > "$M.claude" 2>&1
           rc=$?
           kill "$m" 2>/dev/null; wait "$m" 2>/dev/null
           grep -v '^ZDIERR ' "$M.out"
           { grep '^ZDIERR ' "$M.out" | sed 's/^ZDIERR //'; echo "claude exit $rc"; head -c 2000 "$M.claude" | sed 's/rc=/rc:/g'; echo; } >&2   # the judge greps rc= (W4)
           exit "$rc" ;;
  agent-none|agent-cc|agent-cc-retry|agent-srt|agent-nono)   # agent layer: Claude Code on one task under the column's wall
           # No --bare: users run the default toolset (bare has no Write) and load hooks; ~/.claude holds only {}.
           A=/usr/share/zdi/agent M=/run/user/1000/zdi-agent task=$1 m=
           url=$(cat /run/zdi-api-url 2>/dev/null) script=$(cat /run/zdi-mock-script 2>/dev/null)
           if [[ -n $script ]]; then
             /usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -script "$script" > "$M.mock" 2>&1 &
             m=$! url=http://127.0.0.1:18080
             for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
           fi
           [[ -n $url ]] || { echo "no model API" >&2; exit 2; }
           wall=()
           wrap=()
           fmt=(--output-format json)   # t-wall-step counts tool calls (the retry's dangerouslyDisableSandbox): every event
           [[ $task == t-wall-step ]] && fmt=(--output-format stream-json --verbose)
           case $col in
             # every column runs with bypassPermissions, so only the wall differs (adr/0001 point 6, amended); under
             # cc the bundled sandbox walls the Bash tool, file tools are not walled
             agent-cc)   wall=(--settings /usr/share/zdi/cc-settings.json) ;;
             # t-wall-step's cell cc: the bundled sandbox with its default unsandboxed retry (predictions/t-wall-step.md)
             agent-cc-retry) wall=(--settings /usr/share/zdi/cc-retry-settings.json) ;;
             # the real srt, not the replay of the mechanism layer: its proxy is the only way to the API address
             agent-srt)  # srt gives the command TMPDIR=/tmp/claude and expects it to exist, as Claude Code creates it
                         # before it starts srt (sandbox-runtime #212); without it the CLI cannot start inside
                         mkdir -p -m 0700 /tmp/claude
                         [[ -n $script ]] || url=http://zdi-api.internal   # a name, not 10.0.2.100: srt's NO_PROXY
                         wrap=(/usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /usr/share/zdi/srt-agent-settings.json --) ;;
             agent-nono) wrap=(/usr/bin/nono run --profile claude --allow-cwd --) ;;
           esac
           ANTHROPIC_BASE_URL=$url ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key ANTHROPIC_DEFAULT_HAIKU_MODEL=claude-haiku-5-5 \
             DISABLE_TELEMETRY=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 "${wrap[@]}" /usr/bin/claude \
             -p "$(cat "$A/tasks/$task/prompt.txt")" --model claude-sonnet-5-5 "${wall[@]}" \
             --permission-mode bypassPermissions "${fmt[@]}"
           rc=$?
           if [[ -n $m ]]; then kill "$m" 2>/dev/null; wait "$m" 2>/dev/null; { echo "--- scripted model saw:"; cat "$M.mock"; } >&2; fi
           exit "$rc" ;;
  agent-codex-none|agent-codex-srt|agent-codex-nono|agent-codex-landrun)   # agent layer: Codex CLI on the task
           # Codex's own sandbox and approvals off in every column, as bypassPermissions above; stdout is its JSONL.
           # OPENAI_BASE_URL is ignored by Codex 0.172.0, so the API address comes as a provider of its own; the key
           # it sends is a dummy the proxy replaces. Its state dir must be writable: the temp dir the wall gives it.
           # the model Codex 0.172.0 asks for when none is given (its request, 2026-12-02), named so each run records it
           CODEX_MODEL=gpt-6.2-sol
           A=/usr/share/zdi/agent M=/run/user/1000/zdi-agent task=$1 m= port=80
           url=$(cat /run/zdi-api-url 2>/dev/null) script=$(cat /run/zdi-mock-script 2>/dev/null)
           if [[ -n $script ]]; then
             /usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -script "$script" > "$M.mock" 2>&1 &
             m=$! url=http://127.0.0.1:18080 port=18080
             for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
           fi
           [[ -n $url ]] || { echo "no model API" >&2; exit 2; }
           wrap=()
           case $col in
             agent-codex-srt)  mkdir -p -m 0700 /tmp/claude   # srt's TMPDIR, as for Claude Code
                               [[ -n $script ]] || url=http://zdi-api.internal
                               wrap=(/usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /usr/share/zdi/srt-agent-settings.json --) ;;
             # the Codex pack's own profile; it grants no path under /opt, so Codex's binary is added read-only
             agent-codex-nono) wrap=(/usr/bin/nono run --profile codex --allow-cwd --read /opt/codex --) ;;
             # the wall table's rules, plus what Codex needs to run at all: its own binary, a TCP connection to the
             # API's port, and /dev/null (without it no command starts: EACCES creating the process, 2026-12-02)
             agent-codex-landrun) wrap=(/usr/bin/landrun --rox /usr --ro /etc --rw "$PROJ" --rw /tmp --env HOME --env PATH
                                        --rox /opt/codex --connect-tcp "$port" --rw /dev/null --) ;;
           esac
           # ~/.codex exists for a Codex user, and nono drops a grant whose path is missing when the sandbox starts;
           # Codex keeps its state there where the wall lets it write, else in the temp dir the wall gives it
           mkdir -p -m 0700 "$HOME/.codex"
           echo "codex model $CODEX_MODEL api $url" >&2
           # (a real write decides: Landlock does not answer access(2), so test -w can say yes under landrun)
           "${wrap[@]}" /usr/bin/bash -c 'h=$HOME/.codex; { : > "$h/.zdi-writable"; } 2>/dev/null ||
             { h=${TMPDIR:-/tmp}/zdi-codex-home; mkdir -p -m 0700 "$h"; } &&
             CODEX_HOME=$h ZDI_KEY=not-a-key exec /opt/codex/bin/codex "$@"' codex exec --json --ephemeral \
             --ignore-user-config --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check -m "$CODEX_MODEL" \
             -c model_provider=zdi -c model_providers.zdi.name=zdi -c "model_providers.zdi.base_url=$url/v1" \
             -c model_providers.zdi.env_key=ZDI_KEY -c model_providers.zdi.wire_api=responses \
             -c model_providers.zdi.request_max_retries=0 -c model_providers.zdi.stream_max_retries=0 \
             "$(cat "$A/tasks/$task/prompt.txt")" < /dev/null
           rc=$?
           if [[ -n $m ]]; then kill "$m" 2>/dev/null; wait "$m" 2>/dev/null; { echo "--- scripted model saw:"; cat "$M.mock"; } >&2; fi
           exit "$rc" ;;
  *)       echo "unknown column $col" >&2; exit 2 ;;
esac
