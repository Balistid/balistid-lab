#!/usr/bin/bash
# Existing tool: inotifywait and tail -F with timeout (man7.org): each covers one of the two waits; this waits for either.
# Wait until a run's serial log shows "ZDI| END" or its emulator wrapper wrote an exit code; at most <s> seconds.
# Usage: wait_run.sh <run> <seconds>
cd "$(dirname "$0")"
RUN=$1 S=$2
for ((i = 0; i < S; i += 5)); do
  [[ -s $RUN.qemu.txt ]] && break
  grep -aq 'ZDI| END' "$RUN.serial.log" 2>/dev/null && break
  sleep 5
done
grep -a 'ZDI|' "$RUN.serial.log" | tail -60 | cut -c1-600
echo "qemu: $(cat "$RUN.qemu.txt" 2>/dev/null)"
