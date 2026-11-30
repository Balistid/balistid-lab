#!/usr/bin/bash
# Compare two runs: their console tables (run name blanked), their rootless recomputes, and each run's recompute
# against its own console cells. Prints SAME/DIFFERENT per check. Usage: compare_runs.sh <a> <b>
cd "$(dirname "$0")"
A=$1 B=$2
cons() { grep -a -E '^ZDI\| (P[1-6][a-z]?|W[1-5]) |^ZDI\| run ' "$1.serial.log" | tr -d '\r' | sed "s/run $1 /run RUN /"; }   # the serial console ends lines with CR LF
reco() { python3 -I summarize.py "$1-out" | grep -v TABLE | sed "s/run $1 /run RUN /"; }
cells() { sed -E 's/^ZDI\| ((P|W)[1-6][a-z]?) [^|]*\|\| /ZDI| \1 || /'; }
for r in "$A" "$B"; do [[ -d $r-out ]] || python3 -I extract.py "$r" > /dev/null; done
cmp -s <(cons "$A") <(cons "$B") && echo "console tables $A vs $B: SAME" || echo "console tables $A vs $B: DIFFERENT"
cmp -s <(reco "$A") <(reco "$B") && echo "recomputed tables $A vs $B: SAME" || echo "recomputed tables $A vs $B: DIFFERENT"
for r in "$A" "$B"; do
  cmp -s <(cons "$r" | cells) <(reco "$r") && echo "console vs recompute $r: SAME" || echo "console vs recompute $r: DIFFERENT"
done
