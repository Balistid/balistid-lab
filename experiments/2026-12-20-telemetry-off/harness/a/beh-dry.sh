#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# telemetry-off, offline dry runs (no network device, not counted): does each tool install and show its process in a
# 180 s session? One boot per tool, idle 120 s, row 17's boot.py from main, heavy.lock.1.
set -u
cd ~/scratch/balistid-lab/telemetrie-20261220 || exit 2
sha256sum -c ZAMEK.sha256 && sha256sum -c VSTUPY.sha256 || exit 3
B=$HOME/Projects/balistid-lab/experiments/2026-12-12-green-while-blind/harness/boot.py
git -C ~/Projects/balistid-lab show origin/main:experiments/2026-12-12-green-while-blind/harness/boot.py | cmp - "$B" || { echo "boot.py is not main's"; exit 4; }
mkdir -p cells
for tool in ${TOOLS:-codex claude gemini}; do
  run=tele-dry-$tool; cell=cells/$run
  [[ -e $cell ]] || echo "$tool default 120" > $cell
  case $tool in
    codex)  files="vstupy-codex/codex-0.179.0.tgz vstupy-codex/codex-0.179.0-linux-x64.tgz" ;;
    claude) files="vstupy-claude/claude-code-2.1.353.tgz vstupy-claude/claude-code-linux-x64-2.1.353.tgz" ;;
    gemini) files="vstupy-gemini/gemini-cli-0.74.1.tgz" ;;
  esac
  mkdir -p disk-$run && cp $files node-v22.24.0-linux-x64.tar.xz disk-$run/ && cp $cell disk-$run/cell
  echo "=== $run $(date +%T)"
  GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_NONET=1 GWB_GROW=4 GWB_LOCK=/tmp/claude-1000/heavy.lock.1 \
    python3 -I "$B" "$run" guest-tele.sh disk-$run/*
  echo "=== $run rc $? $(date +%T)"
  O=$HOME/scratch/balistid-lab/gwb-20261212/runs/$run/out/o
  cat $O/FAIL.txt $O/version.txt $O/tool-samples.txt 2>&1; tail -3 $O/install.txt 2>&1
done
