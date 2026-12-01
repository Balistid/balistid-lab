#!/usr/bin/bash
# Run a command inside one column's sandbox, in the settings RESULTS.txt quotes with their sources. Runs as uid 1000
# in the project directory. Usage: launch.sh <none|srt|nono|landrun> <command...>
source /usr/share/zdi/rows.sh
col=$1; shift
case $col in
  none)    exec "$@" ;;
  srt)     exec /usr/bin/bwrap --args 3 -- /opt/srt-0.0.77/vendor/seccomp/x64/apply-seccomp "$@" 3< /usr/share/zdi/srt.args ;;
  nono)    exec /usr/bin/nono run --profile claude --allow-cwd -- "$@" ;;
  landrun) exec /usr/bin/landrun --rox /usr --ro /etc --rw "$PROJ" --rw /tmp --env HOME --env PATH -- "$@" ;;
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
  agent-none|agent-cc|agent-srt|agent-nono)   # agent layer: Claude Code on one task under the column's wall
           # No --bare: users run the default toolset (bare has no Write) and load hooks; ~/.claude holds only {}.
           A=/usr/share/zdi/agent M=/run/user/1000/zdi-agent task=$1 m=
           url=$(cat /run/zdi-api-url 2>/dev/null) script=$(cat /run/zdi-mock-script 2>/dev/null)
           if [[ -n $script ]]; then
             /usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -script "$script" > "$M.mock" 2>&1 &
             m=$! url=http://127.0.0.1:18080
             for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
           fi
           [[ -n $url ]] || { echo "no model API" >&2; exit 2; }
           wall=() wrap=() mode=bypassPermissions
           case $col in
             # adr/0001 point 6: Claude Code's own column in the mode a user runs (the default), since its file tools
             # are held by permission rules, not by the sandbox; the other columns' wall is the sandbox itself
             agent-cc)   wall=(--settings /usr/share/zdi/cc-settings.json) mode=default ;;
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
             --permission-mode "$mode" --output-format json
           rc=$?
           if [[ -n $m ]]; then kill "$m" 2>/dev/null; wait "$m" 2>/dev/null; { echo "--- scripted model saw:"; cat "$M.mock"; } >&2; fi
           exit "$rc" ;;
  *)       echo "unknown column $col" >&2; exit 2 ;;
esac
