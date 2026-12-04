#!/usr/bin/bash
# Existing tool: srt's own library (https://github.com/anthropics/sandbox-runtime): wrapWithSandbox gives the command, but its CLI has no dry-run flag (README, 2026-12-04).
# Capture the bubblewrap command sandbox-runtime builds for the generic home <home> into capture-<run>/. Nothing is
# sandboxed or executed: bwrap is a recording stand-in, socat one that leaves a plain file where a bridge socket would
# be. The settings file is the home's own ~/.srt-settings.json (the CLI's default path). TMPDIR and
# CLAUDE_CODE_TMPDIR are left to the runtime's defaults.
# Usage: SRT_PKG=<dir of the installed @anthropic-ai/sandbox-runtime package> tools/capture.sh <home> <run>
#        (default SRT_PKG: "$(npm root -g)/@anthropic-ai/sandbox-runtime")
set -euo pipefail
T=$(cd "$(dirname "$0")/.." && pwd)
H=${1:?home} R=${2:?run}
[[ $H =~ ^[a-z0-9]+$ && $R =~ ^[a-z0-9]+$ ]] || { echo "bad name" >&2; exit 2; }
P=${SRT_PKG:-$(npm root -g)/@anthropic-ai/sandbox-runtime}
NODE=$(command -v node)
V=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["version"])' "$P/package.json")
[[ $V == 0.0.77 ]] || { echo "sandbox-runtime is $V, this trial pins 0.0.77" >&2; exit 2; }
FAKE=$T/home-$H/home/dev
[[ -e $T/capture-$R || -e $T/capture-$R.log ]] && { echo "capture-$R exists" >&2; exit 2; }
find "$FAKE" -printf '%y %m %s %P\n' | sort > "$T/capture-$R.home-before.txt"
cd "$FAKE/work/app"
env -i HOME="$FAKE" PATH="$T/tools/shim:/usr/bin" TMPDIR=/tmp ZDI_SHIM_LOG="$T/capture-$R.shim.log" SRT_DEBUG=true \
  "$NODE" "$T/tools/capture_argv.mjs" "$P" "$FAKE/.srt-settings.json" "$T/capture-$R" > "$T/capture-$R.log" 2>&1
find "$FAKE" -printf '%y %m %s %P\n' | sort > "$T/capture-$R.home-after.txt"
cmp -s "$T/capture-$R.home-before.txt" "$T/capture-$R.home-after.txt" && same=unchanged || same=CHANGED
echo "capture-$R srt $V: $(grep -c . "$T/capture-$R.shim.log" 2>/dev/null || echo 0) stand-in calls, home $same"
