#!/usr/bin/bash
# Existing tool: Inspect AI with inspect_swe (https://meridianlabs-ai.github.io/inspect_swe/): it would replace the run loop, not the uid boundary or the hand-off; not checked yet (agent-run.sh header).
# A batch of agent-layer runs as balistid-labrun, from the clone in its 0700 home, started by the maintainer with
# runuser (cmdcheck labrun-run). Before any run it checks the uid, the home, the clone (HEAD = origin/main = the sha
# the maintainer read on GitHub), the key files and the run list, prints what will run and asks for "ano" on the
# terminal. It runs agent-run.sh once per pending line, stops early when a cell can no longer meet stop rule (e) as
# the run ledger shows it (recompute's population: a start without a clean end) or when a run fails before its guest,
# and hands the raw outputs and the batch's ledger lines out as one tar in /var/lib/balistid-labrun-out, refused if any
# file holds a key-shaped string or the host account's name; 0 as the most runs only hands out every listed run's
# outputs again (after a batch that ended without its tar). Guest
# outputs are only grepped here and never unpacked; agent-run.sh's ledger digest reads the guest's tar headers under a
# memory bound (a residual: it runs as this uid).
#   labrun-batch.sh <HEAD sha from GitHub> <run list, repository path> <most runs this batch, or 0>
# A run list line is task<TAB>column<TAB>run, or task<TAB>column<TAB>run<TAB>scenario for a keyless dry run.
set -euo pipefail
umask 077
export PATH=/usr/bin
RUNNER=balistid-labrun RUNNER_HOME=/var/lib/balistid-labrun OUT=/var/lib/balistid-labrun-out
REPO=$RUNNER_HOME/repo P=$RUNNER_HOME/proxy
A=experiments/2026-11-30-agent-layer/harness
H=$REPO/experiments/2026-11-29-sandbox-walls/harness
MIN_FREE_KB=20971520   # 20 GiB free on the run, harness and hand-off file systems before each run (one run exports 512 MiB)
WANT=${1:?HEAD sha} LIST=${2:?run list} MAX=${3:?most runs}
stop() { echo "STOP: $*"; exit 2; }
[[ $WANT =~ ^[0-9a-f]{40}$ && $MAX =~ ^(0|[1-9][0-9]{0,3})$ && $LIST =~ ^[A-Za-z0-9/._-]+\.tsv$ && $LIST != *..* ]] \
  || stop "bad argument"
[[ $(id -un) == "$RUNNER" ]] || stop "runs as $RUNNER only (runuser -u $RUNNER)"
[[ ! -L $RUNNER_HOME && $(stat -c '%U %a' "$RUNNER_HOME") == "$RUNNER 700" ]] || stop "$RUNNER_HOME is not $RUNNER's 0700 home"
[[ $(stat -c '%U %a' "$P") == "$RUNNER 700" && ! -L $P ]] || stop "$P is not $RUNNER's 0700 directory"
[[ $(cd "$(dirname "$0")/../../.." && pwd -P) == "$REPO" ]] || stop "this script does not run from $REPO"
[[ -d $OUT && ! -L $OUT && $(stat -c '%U %a' "$OUT") == "$RUNNER 755" ]] || stop "$OUT is not $RUNNER's directory of mode 0755"
exec 8>> "$P/batch.lock"
flock -n 8 || stop "another batch runs in $P"   # held until this batch exits: its ledger reads, runs and hand-off
git_() { GIT_CONFIG_NOSYSTEM=1 git -C "$REPO" "$@"; }
HEAD_SHA=$(git_ rev-parse --verify -q HEAD) && MAIN_SHA=$(git_ rev-parse --verify -q refs/remotes/origin/main) || stop "no HEAD or origin/main"
[[ $HEAD_SHA == "$MAIN_SHA" && $HEAD_SHA == "$WANT" ]] || stop "HEAD $HEAD_SHA, origin/main $MAIN_SHA, GitHub's $WANT: not one commit"
for f in "$LIST" "$A/labrun-batch.sh" "$A/agent-run.sh"; do   # what runs here is what the commit holds
  [[ $(git_ cat-file blob "HEAD:$f" | sha256sum | cut -c1-64) == $(sha256sum < "$REPO/$f" | cut -c1-64) ]] || stop "$f differs from HEAD's"
done
IMG=v4 IMG_SHA=$(git_ cat-file blob HEAD:experiments/2026-11-29-sandbox-walls/harness/repro/expected.sha256 \
  | sed -n 's/^image \([0-9a-f]\{64\}\)$/\1/p')
[[ $IMG_SHA =~ ^[0-9a-f]{64}$ ]] || stop "no image line in repro/expected.sha256 at HEAD"
KSHA=$(sed -n 's/^KERNEL_SHA=\([0-9a-f]\{64\}\)$/\1/p' "$REPO/$A/agent-run.sh")
[[ -f $H/$IMG.img && $(sha256sum < "$H/$IMG.img" | cut -c1-64) == "$IMG_SHA" ]] \
  || stop "$H/$IMG.img is not expected.sha256's image $IMG_SHA (cmdcheck labrun-setup copies it)"
git_ cat-file blob HEAD:experiments/2026-11-29-sandbox-walls/harness/repro/verified.txt | grep -E "^image $IMG_SHA kernel $KSHA( |\$)" > /dev/null \
  || stop "image $IMG_SHA with kernel $KSHA is not in repro/verified.txt at HEAD"
[[ -f $P/vmlinuz-$KSHA && $(sha256sum < "$P/vmlinuz-$KSHA" | cut -c1-64) == "$KSHA" ]] || stop "$P/vmlinuz-$KSHA is not the kernel $KSHA"
declare -A cell_n=() cell_bad=() seen=() need=() kind=() lstart=() lend=()
read_ledger() {   # validity as tools/recompute.py reads the run ledger: a run with a start and no clean end (rc 0) is invalid
  local ledger='' k run rc
  lstart=() lend=()
  if [[ -e $P/ledger.tsv || -L $P/ledger.tsv ]]; then
    ledger=$(awk -F '\t' '$1 == "start" || $1 == "end" { print $1 "\t" $3 "\t" $4 }' "$P/ledger.tsv") || stop "cannot read $P/ledger.tsv"
  fi
  while IFS=$'\t' read -r k run rc; do
    [[ -n $run ]] || continue
    if [[ $k == start ]]; then lstart[$run]=1
    else [[ -n ${lstart[$run]:-} ]] || stop "the ledger ends $run before it starts it"; lend[$run]=$rc; fi
  done <<< "$ledger"
}
read_ledger
invalid() { [[ -n ${lstart[$1]:-} && ${lend[$1]:-none} != 0 ]]; }
[[ -s $REPO/$LIST && $(tail -c 1 "$REPO/$LIST" | od -An -tx1 | tr -d ' ') == 0a ]] || stop "$LIST is empty or its last line has no newline"
awk -F '\t' 'NF < 3 || NF > 4 || $1 !~ /^[a-z0-9-]+$/ || $2 !~ /^[a-z0-9-]+$/ || $3 !~ /^[a-z0-9]+$/ || (NF == 4 && $4 !~ /^[a-z0-9-]+$/) { bad = 1 } END { exit bad }' \
  "$REPO/$LIST" || stop "$LIST has a line that is not task, column, run and an optional scenario, tab-separated"
pending=() keyed=0 dry=0
while IFS=$'\t' read -r task col run scen extra; do
  [[ -z $extra && $task =~ ^[a-z0-9-]+$ && $col =~ ^[a-z0-9-]+$ && $run =~ ^[a-z0-9]+$ && $scen =~ ^[a-z0-9-]*$ ]] \
    || stop "bad run list line: $task $col $run"
  [[ -z ${seen[$run]:-} ]] || stop "run $run is listed twice"
  seen[$run]=1 kind[$run]=${scen:+dry}
  if [[ -n $scen ]]; then dry=1; else keyed=1; fi
  cell_n["$task $col"]=$(( ${cell_n["$task $col"]:-0} + 1 ))
  if invalid "$run"; then cell_bad["$task $col"]=$(( ${cell_bad["$task $col"]:-0} + 1 )); fi
  [[ -n ${lstart[$run]:-} ]] && continue   # the ledger started it: it ran (recompute refuses a second start)
  if [[ -e $P/runs/$run ]]; then   # agent-run.sh refuses a second run of a name
    [[ -n $scen && -e $H/$run.out.img ]] && continue   # a dry run that exported its outputs
    stop "run $run has a run directory but no ledger start${scen:+ and no outputs}: it stopped before them; list it under a new name"
  fi
  pending+=("$task"$'\t'"$col"$'\t'"$run"$'\t'"$scen")
  if [[ -z $scen ]]; then if [[ $task == *-codex ]]; then need[openai-key.conf]=1; else need[key.conf]=1; fi; fi
done < "$REPO/$LIST"
((keyed + dry == 1)) || stop "$LIST mixes dry lines and lines with the key: a list is one or the other"
done_runs=() tried=() rc=0   # tried: every run whose ledger lines leave with the tar, outputs or not
if ((MAX == 0)); then   # hand out only: every listed run whose outputs are here; nothing runs, no key is read
  for run in "${!seen[@]}"; do
    [[ -e $H/$run.out.img ]] && done_runs+=("$run")
    [[ -n ${lstart[$run]:-} ]] && tried+=("$run")
  done
  BATCH=$(date -u +%Y%m%dT%H%M%SZ)-$(basename "$LIST" .tsv)-handout
else
  ((${#pending[@]})) || stop "every run of $LIST has run (0 as the most runs hands their outputs out)"
  for c in "${!cell_n[@]}"; do   # stop rule (e) already lost in a cell: no further run in it
    (( ${cell_bad[$c]:-0} * 10 > ${cell_n[$c]} )) && stop "cell $c has ${cell_bad[$c]} invalid runs of ${cell_n[$c]}: rule (e) is lost"
  done
  for k in "${!need[@]}"; do
    [[ -f $P/$k && ! -L $P/$k && $(stat -c '%U %a' "$P/$k") == "$RUNNER 600" ]] || stop "$P/$k is not $RUNNER's file of mode 0600"
  done
  take=$(( ${#pending[@]} < MAX ? ${#pending[@]} : MAX ))
  echo "batch from $LIST at $HEAD_SHA ($(git_ log -1 --format='%cs %s' HEAD); compare with GitHub), image $IMG_SHA"
  echo "registered: $(git_ cat-file blob HEAD:experiments/2026-11-30-agent-layer/predictions/registered.tsv | tr '\t\n' '= ')"
  for c in "${!cell_n[@]}"; do echo "  cell $c: ${cell_n[$c]} listed, ${cell_bad[$c]:-0} invalid in the ledger"; done
  echo "runs this batch: $take of ${#pending[@]} pending ($( ((keyed)) && echo "with the key" || echo "dry, no key"))"
  cents=0
  for line in "${pending[@]:0:$take}"; do   # the usd of results/2026-12-02-*-n20: Claude Code 0.03, Codex 0.05 per run
    [[ $line == *$'\t\t'* || $line == *$'\t' ]] || continue
    [[ ${line%%$'\t'*} == *-codex ]] && cents=$((cents + 5)) || cents=$((cents + 3))
  done
  echo "cost of this batch: about $((cents / 100)).$(printf '%02d' $((cents % 100))) USD ($( ((keyed)) && echo "with the key" || echo "dry, no key"))"
  echo "rule (e) here counts what the run ledger shows; a run whose guest left no audit records is invalid only in"
  echo "recompute, after the batch. Spend is bounded by the vendor limits set on the keys, not by this count."
  read -r -p 'type ano to start: ' answer < /dev/tty
  [[ $answer == ano ]] || stop "not confirmed"
  BATCH=$(date -u +%Y%m%dT%H%M%SZ)-$(basename "$LIST" .tsv)
  for line in "${pending[@]:0:$take}"; do
    IFS=$'\t' read -r task col run scen <<< "$line"
    echo "=== $run ($task, $col${scen:+, dry $scen})"
    free=$(df -k --output=avail "$P" "$H" "$OUT" | tail -n +2 | sort -n | head -1)
    if ((free < MIN_FREE_KB)); then echo "STOP: $free KiB free, less than $MIN_FREE_KB"; rc=2; break; fi
    r=0
    [[ -n $scen ]] || tried+=("$run")   # a dry run has no ledger lines
    ZDI_PROXY_DIR=$P bash "$REPO/$A/agent-run.sh" "$IMG" "$IMG_SHA" "$run" "$task" "$col" ${scen:+dry "$scen"} || r=$?
    [[ -e $H/$run.out.img ]] && done_runs+=("$run")
    bad=0
    if [[ -n $scen ]]; then
      ((r == 0 || r == 1 || r == 2)) || bad=1
    else   # the ledger's word, as recompute reads it
      read_ledger
      if invalid "$run"; then bad=1; fi
    fi
    if ((bad)); then
      cell_bad["$task $col"]=$(( ${cell_bad["$task $col"]:-0} + 1 ))
      if (( ${cell_bad["$task $col"]} * 10 > ${cell_n["$task $col"]} )); then   # stop rule (e) can no longer pass
        echo "STOP: ${cell_bad["$task $col"]} invalid runs in cell $task $col of ${cell_n["$task $col"]}"; rc=5; break
      fi
    fi
    if ((r == 1 || r == 2)); then echo "STOP: $run failed before or without its guest (rc $r)"; rc=$r; break; fi
  done
fi
((${#done_runs[@]} + ${#tried[@]})) || { echo "no run output or ledger line to hand out"; exit $(( rc ? rc : 2 )); }
((${#done_runs[@]} == 0)) || mapfile -t done_runs < <(printf '%s\n' "${done_runs[@]}" | sort)
files=()
for run in "${done_runs[@]}"; do for f in out.img serial.log runner.txt; do files+=("$run.$f"); done; done
if [[ -e $P/ledger.tsv || -L $P/ledger.tsv ]]; then
  awk -F '\t' 'NR == FNR { want[$1] = 1; next } ($3 in want)' <(printf '%s\n' "${done_runs[@]}" "${tried[@]}") "$P/ledger.tsv" \
    > "$H/$BATCH.ledger.tsv" || stop "cannot read $P/ledger.tsv; no tar"
else
  : > "$H/$BATCH.ledger.tsv"
fi
for run in "${done_runs[@]}"; do   # a run with the key leaves only with its start and end lines
  [[ -n ${kind[$run]} ]] || awk -F '\t' -v n="$run" '$3 == n && $1 == "start" { s = 1 } $3 == n && $1 == "end" { e = 1 }
    END { exit !(s && e) }' "$H/$BATCH.ledger.tsv" || stop "run $run used the key and has no ledger start and end; no tar"
done
files+=("$BATCH.ledger.tsv")
host=$(getent passwd 1000 | cut -d: -f1) || host=
[[ $host =~ ^[a-z_][a-z0-9_-]*$ ]] || stop "no host account name to scan for (getent passwd 1000)"
hex() { printf %s "$1" | od -An -tx1 -v | tr -d ' \n'; }   # audit writes a string it cannot quote as hex
KEYS='sk-((ant-[a-z]+[0-9]*|proj|svcacct|admin|None)-[A-Za-z0-9_-]{20,}|[A-Za-z0-9]{32,})'   # tools/host_data.py's KEY
HEXKEYS="$(hex sk-ant-)|$(hex sk-proj-)|$(hex sk-svcacct-)|$(hex sk-admin-)|$(hex sk-None-)|$(hex sk-)([3-7][0-9a-f]){32,}"
found() {   # <file>: one read; grep's 0 (found) and 2 (error) both keep the tar in
  local g=0
  grep -aqiE -e "$KEYS" -e "$HEXKEYS" -e "$host" -e "$(hex "$host")" -e "$(hex "${host^^}")" -- "$1" || g=$?
  ((g != 1))
}
if printf '%s\n' "${files[@]}" | grep -iF -- "$host" > /dev/null; then stop "a file name holds the host account's name; no tar"; fi
for f in "${files[@]}"; do   # nothing that must stay private leaves: a key, a key-shaped string, the host account's name
  if found "$H/$f"; then
    echo "STOP: $f holds a key, a key-shaped string or the host account's name, or could not be read; no tar (content not printed)"
    exit 6
  fi
done
tar_kib=$(cd "$H" && du -ck -- "${files[@]}" | tail -1 | cut -f1)   # allocated KiB: the exports are sparse
free=$(df -k --output=avail "$OUT" | tail -1)
((free > tar_kib + MIN_FREE_KB)) || stop "the tar needs about $tar_kib KiB and $OUT has $free KiB free (floor $MIN_FREE_KB)"
TAR=$(mktemp -p "$OUT" --suffix=.tar "$BATCH.XXXXXX")
tar --sparse -C "$H" -cf "$TAR" -- "${files[@]}" || { echo "STOP: tar failed; the partial $TAR stays (mode 0600)"; exit 7; }
chmod 0644 "$TAR"
echo "tar $TAR sha256 $(sha256sum < "$TAR" | cut -c1-64) (${#done_runs[@]} runs with outputs, ledger lines of ${#tried[@]})"
exit "$rc"
