#!/usr/bin/bash
# Existing tool: none found (searched Inspect AI's log commands for a run comparison, 2026-12-04).
# Compare two runs by their rootless recomputes (run name blanked); since image v4 the guest prints no verdicts, only
# observations. Prints SAME or DIFFERENT. Usage: compare_runs.sh <a> <b>
cd "$(dirname "$0")"
A=$1 B=$2
reco() { python3 -I summarize.py "$1-out" | grep -v TABLE | sed "s/run $1 /run RUN /"; }
for r in "$A" "$B"; do
  [[ -d $r-out ]] || python3 -I extract.py "$r" > /dev/null || { echo "$r: no output to compare"; exit 1; }
  python3 -I summarize.py "$r-out" > /dev/null || { echo "$r: the recompute failed"; exit 1; }
  [[ $(reco "$r" | grep -cE '^ZDI\| [PW][0-9]') -gt 0 ]] || { echo "$r: no cell to compare"; exit 1; }
done
cmp -s <(reco "$A") <(reco "$B") && { echo "recomputed tables $A vs $B: SAME"; exit 0; }
echo "recomputed tables $A vs $B: DIFFERENT"; exit 1
