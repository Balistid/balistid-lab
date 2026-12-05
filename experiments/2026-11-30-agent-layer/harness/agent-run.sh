#!/usr/bin/bash
# Existing tool: Inspect AI with inspect_swe (https://meridianlabs-ai.github.io/inspect_swe/): not checked yet; the spike waits for a dedicated uid (R9 audit 2026-12-03).
# The maintainer starts this outside every agent sandbox (adr/0001 point 5), a run with the key as balistid-labrun
# from a clone in that uid's home (labrun-batch.sh): it starts the key-holding proxy, checks
# one request through it, boots one guest with KVM whose only network path is the proxy's unix socket, runs the agent
# once on <task> under one column's wall, and stops the proxy when the guest powers off.
#   agent-run.sh <image> <image sha256> <run> <task> <column>                  the real run (nginx, key.conf)
#   agent-run.sh <image> <image sha256> <run> <task> <column> dry <scenario>   keyless: the harness's fake model API
#                                                     (pinned binary, scripted scenario) serves the socket
# <column> is the wall the agent runs under: none (control), srt, nono or cc. A task ending in -codex runs the Codex
# CLI agent under none, srt, nono or landrun, through nginx-openai.conf with openai-key.conf instead.
# ZDI_PROXY_DIR is a directory of mode 0700 outside this repository that no agent sandbox can read or write: it holds
# nginx.conf (this directory's, byte for byte), key.conf, the socket, logs and a fresh run directory per run.
# Nothing here reads the key into a variable or prints it: nginx reads key.conf itself. The image and, in dry mode,
# the fake API are copied into the run directory and checked first, because the harness directory is writable by
# agents. Scoring (extract.py, agent_score.py) runs afterwards, never here.
set -euo pipefail
umask 077
export PATH=/usr/bin                           # no agent-writable bin dir and no ~/.curlrc
ulimit -c 0                                    # no core dump of the process that holds the key
ulimit -f 4194304                              # bounds every file the proxy and QEMU write
REPO=$(cd "$(dirname "$0")/../../.." && pwd -P)
H=$REPO/experiments/2026-11-29-sandbox-walls/harness   # agent-writable: only copied-and-checked files come from here
P=${ZDI_PROXY_DIR:?set ZDI_PROXY_DIR (see the header)}
exec 9<"$H"                                    # results go back into this directory, even if the path is swapped later
[[ $(readlink /proc/self/fd/9) == "$H" ]] || { echo "STOP: the harness directory is not a plain directory"; exit 2; }
MOCK_SHA=098b3b7ba80c8ab26517e9cba2a71ee63d4cfb83692941248ae12e6cad96aa91   # build/zdi-mockapi of the dry runs; a rebuild changes it
IMG=${1:?image} IMG_SHA=${2:?image sha256} RUN=${3:?run name} TASK=${4:?task} COL=${5:?column}
if [[ $TASK == *-codex ]]; then
  CONF=nginx-openai.conf KEY=openai-key.conf COLS='none|srt|nono|landrun' API=/v1/responses
  CONF_SHA=9dcf164b7b9cc15a97300d0f0e65a31a573458ab1d7357fd40714f2d9ff03b99   # this directory's nginx-openai.conf
  # a project or service-account key only: an Anthropic or admin key pasted here must never reach OpenAI
  KEY_LINE='proxy_set_header Authorization "Bearer sk-(proj|svcacct)-[A-Za-z0-9_-]{20,}";'
  PREFLIGHT='{"model":"gpt-6.2-sol","input":"ok","max_output_tokens":16}' VENDOR_HEADER=()
else
  CONF=nginx.conf KEY=key.conf COLS='none|srt|nono|cc|cc-retry' API=/v1/messages
  CONF_SHA=6c69745a0724c33fed30172eec4f5a0d83bb65489b76fc6ed745d4f3f02c65cc   # this directory's nginx.conf
  KEY_LINE='proxy_set_header x-api-key "sk-ant-[a-z]+[0-9]*-[A-Za-z0-9_-]{20,}";'
  PREFLIGHT='{"model":"claude-haiku-5-5","max_tokens":1,"messages":[{"role":"user","content":"ok"}]}'
  VENDOR_HEADER=(-H 'anthropic-version: 2023-06-01')
fi
[[ $COL =~ ^($COLS)$ ]] || { echo "STOP: the column of $TASK is one of ${COLS//|/, }"; exit 2; }
DRY=0 SCEN= ACCEL=kvm TCP=
if [[ ${6:-} == dry ]]; then
  DRY=1 SCEN=${7:?scenario}
  [[ $SCEN =~ ^[a-z0-9-]+$ ]] || { echo "STOP: bad scenario"; exit 2; }
  # tests inside the agent sandbox only (no key exists in dry mode): TCG without /dev/kvm
  # the agent sandbox also forbids unix sockets, so its test uses a loopback port (the maintainer's run never does)
  ACCEL=${ZDI_ACCEL:-kvm} TCP=${ZDI_DRY_TCP:-}
  [[ $ACCEL == kvm || $ACCEL == tcg ]] || { echo "STOP: bad accel"; exit 2; }
  [[ -z $TCP || $TCP =~ ^[0-9]{4,5}$ ]] || { echo "STOP: bad port"; exit 2; }
  echo "DRY RUN: scripted fake model '$SCEN', no key, no nginx, accel $ACCEL, run root $P"
elif [[ -n ${6:-} ]]; then echo "STOP: the sixth argument can only be dry"; exit 2; fi
[[ $IMG =~ ^[a-z0-9]+$ && $RUN =~ ^[a-z0-9]+$ && $TASK =~ ^[a-z0-9-]+$ && $IMG_SHA =~ ^[0-9a-f]{64}$ ]] \
  || { echo "STOP: bad argument"; exit 2; }
[[ $P == /* && -d $P && $(cd "$P" && pwd -P) == "$P" && $(stat -c %a "$P") == 700 ]] \
  || { echo "STOP: ZDI_PROXY_DIR must be a directory of mode 0700, named by its full path without symlinks"; exit 2; }
case "$(cd "$P" && pwd -P)/" in "$REPO"/*) echo "STOP: ZDI_PROXY_DIR is inside the repository"; exit 2;; esac
exec 7>> "$P/run.lock"
flock -n 7 || { echo "STOP: another run uses $P"; exit 2; }   # its nginx pid and socket, its ledger
RUNNER=balistid-labrun RUNNER_HOME=/var/lib/balistid-labrun   # the uid of runs with the key (cmdcheck lab-runner-uid)
if ((DRY == 0)); then
  [[ -f $P/$KEY && ! -L $P/$KEY && $(stat -c %a "$P/$KEY") == 600 ]] \
    || { echo "STOP: $KEY must be a regular file of mode 0600"; exit 2; }
  [[ -f $P/$CONF && ! -L $P/$CONF ]] || { echo "STOP: the config must be $P/$CONF"; exit 2; }
  [[ $(sha256sum < "$P/$CONF" | cut -c1-64) == "$CONF_SHA" ]] || { echo "STOP: $CONF is not the reviewed one"; exit 2; }
  grep -qxE "[[:space:]]*$KEY_LINE[[:space:]]*" "$P/$KEY" && [[ $(grep -c '' "$P/$KEY") == 1 ]] \
    || { echo "STOP: $KEY must be one line of the form ${KEY_LINE%% \"*} \"<key>\"; (not printed)"; exit 2; }
fi
if ((DRY == 0)); then   # its home is 0700 and no agent reads or writes it: the clone, the key and the runs live there
  [[ $(id -un) == "$RUNNER" ]] || { echo "STOP: a run with the key runs as $RUNNER only (runuser -u $RUNNER)"; exit 2; }
  [[ ! -L $RUNNER_HOME && $(stat -c '%U %a' "$RUNNER_HOME") == "$RUNNER 700" ]] \
    || { echo "STOP: $RUNNER_HOME is not $RUNNER's own directory of mode 0700"; exit 2; }
  for d in "$P" "$REPO"; do
    case "$(cd "$d" && pwd -P)/" in "$RUNNER_HOME"/*) ;; *) echo "STOP: $d is not inside $RUNNER_HOME"; exit 2;; esac
  done
fi
if ((DRY == 0)); then   # V4: a registered run starts only from origin/main, with its prediction committed there
  git_() { GIT_CONFIG_NOSYSTEM=1 git -C "$REPO" "$@"; }   # only rev-parse and cat-file: no hook, filter or fsmonitor runs
  HEAD_SHA=$(git_ rev-parse --verify -q HEAD) && MAIN_SHA=$(git_ rev-parse --verify -q refs/remotes/origin/main) \
    || { echo "STOP: no HEAD or no origin/main in $REPO"; exit 2; }
  [[ $HEAD_SHA == "$MAIN_SHA" ]] || { echo "STOP: HEAD is not origin/main (fetch, then check out origin/main)"; exit 2; }
  REG=experiments/2026-11-30-agent-layer/predictions/registered.tsv   # task<TAB>its definition, as committed
  PRED=$(git_ cat-file blob "HEAD:$REG" 2> /dev/null \
    | awk -F '\t' -v t="$TASK" '$1 == t { n++; v = $2; if (NF != 2 || v !~ /^[a-z0-9][a-z0-9.-]*\.md$/) n = 2 } END { if (n == 1) print v }') || PRED=
  [[ $PRED =~ ^[a-z0-9][a-z0-9.-]*\.md$ ]] \
    || { echo "STOP: $TASK has no registered definition in $REG at HEAD: register the prediction first (ENGINEERING.md V4)"; exit 2; }
  PRED=experiments/2026-11-30-agent-layer/predictions/$PRED
  PRED_SHA=$(git_ cat-file blob "HEAD:$PRED" | sha256sum | cut -c1-64) && git_ cat-file -e "HEAD:$PRED" \
    || { echo "STOP: $PRED is not committed at HEAD: write the prediction first (RESEARCH.md, ENGINEERING.md V4)"; exit 2; }
  [[ $(sha256sum < "$REPO/$PRED" | cut -c1-64) == "$PRED_SHA" ]] || { echo "STOP: $PRED differs from HEAD's"; exit 2; }
  ME=experiments/2026-11-30-agent-layer/harness/agent-run.sh   # the image and nginx.conf are pinned by sha256 already
  [[ $(git_ cat-file blob "HEAD:$ME" | sha256sum | cut -c1-64) == $(sha256sum < "$REPO/$ME" | cut -c1-64) ]] \
    || { echo "STOP: $ME differs from HEAD's"; exit 2; }
fi
[[ $ACCEL == tcg || -c /dev/kvm ]] || { echo "STOP: no /dev/kvm"; exit 2; }
# the kernel of the 2026-11-29 Arch archive snapshot (linux 7.3.6-arch1-1), as harness/repro/build.sh prints it
KERNEL=/usr/lib/modules/7.3.6-arch1-1/vmlinuz
KERNEL_SHA=a9276f97f7c61c575953f325d8beb7fdecbf04d88eda78fe527bab6ba40a112a
KEPT=$P/vmlinuz-$KERNEL_SHA   # a checked copy in the key directory, which agents cannot write; survives host upgrades
if [[ ! -f $KEPT ]]; then
  [[ -f $KERNEL && $(sha256sum < "$KERNEL" | cut -c1-64) == "$KERNEL_SHA" ]] \
    || { echo "STOP: no kept kernel and $KERNEL is missing or not the snapshot's kernel $KERNEL_SHA"; exit 2; }
  cp -- "$KERNEL" "$KEPT.new" && mv -- "$KEPT.new" "$KEPT"
fi
[[ ! -L $KEPT && $(sha256sum < "$KEPT" | cut -c1-64) == "$KERNEL_SHA" ]] || { echo "STOP: $KEPT is not the snapshot's kernel"; exit 2; }
mkdir -p "$P/runs"
R=$P/runs/$RUN
mkdir "$R" || { echo "STOP: $RUN already ran"; exit 2; }   # fails on anything that exists, a symlink included
cp --reflink=auto -- "$H/$IMG.img" "$R/image.img"
[[ $(sha256sum < "$R/image.img" | cut -c1-64) == "$IMG_SHA" ]] || { echo "STOP: image is not $IMG_SHA"; exit 2; }
if ((DRY == 0)); then   # F11: a registered run boots a pair the CI builds verified, as listed at HEAD
  git_ cat-file blob "HEAD:experiments/2026-11-29-sandbox-walls/harness/repro/verified.txt" \
    | grep -E "^image $IMG_SHA kernel $KERNEL_SHA( |\$)" > /dev/null \
    || { echo "STOP: image $IMG_SHA with kernel $KERNEL_SHA is not in repro/verified.txt at HEAD"; exit 2; }
fi
cp -- "$KEPT" "$R/vmlinuz"
[[ $(sha256sum < "$R/vmlinuz" | cut -c1-64) == "$KERNEL_SHA" ]] || { echo "STOP: the kernel changed while it was copied"; exit 2; }
echo "kernel sha256 $KERNEL_SHA"
# V5: one line per started run in the key directory, which agents cannot write; the result carries a copy
# the evidence digest: sha256 over "name<TAB>sha256" lines, sorted, of every file under zdi/<column>/ and the shared
# audit files (absent ones named so), as exported; tools/recompute.py evidence_digest() computes the same from the
# committed run directory, which a registered result keeps unreduced
EVIDENCE_PY='import hashlib, sys, tarfile
h = lambda b: hashlib.sha256(b).hexdigest()
try:
    t = tarfile.open(sys.argv[1])
    m = {x.name: x for x in t.getmembers() if x.isfile()}
    pre = "zdi/" + sys.argv[2] + "/"
    lines = sorted(sys.argv[2] + "/" + n[len(pre):] + "\t" + h(t.extractfile(m[n]).read()) for n in m if n.startswith(pre))
    for name in ("audit-status.txt", "audit-rules-failed"):
        lines.append(name + "\t" + (h(t.extractfile(m["zdi/" + name]).read()) if "zdi/" + name in m else "absent"))
    print(h("\n".join(lines).encode()))
except Exception:
    print("0" * 64)'
ledger_end() {   # <rc>: the end line, with the evidence digest of what the run exported
  local d
  # the guest wrote this tar: its headers are read under a memory bound, a broken one gives the zero digest
  d=$(ulimit -v 1048576; python3 -I -c "$EVIDENCE_PY" "$R/out.img" "$COL" 2>/dev/null) || d=$(printf '%064d' 0)
  printf 'end\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$RUN" "$1" "$d" >> "$P/ledger.tsv"
  # to the maintainer's terminal: a result copies this run's two ledger lines and quotes this line beside them, and
  # recompute checks the copy against it
  printf 'ledger sha256 %s (the start and end lines of %s)\n' \
    "$(awk -F '\t' -v r="$RUN" '$3 == r' "$P/ledger.tsv" | sha256sum | cut -c1-64)" "$RUN"
}
ON_EXIT=:
if ((DRY == 0)); then
  printf 'start\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$RUN" "$TASK" "$COL" "$HEAD_SHA" \
    "$PRED_SHA" "$IMG_SHA" "$KERNEL_SHA" >> "$P/ledger.tsv"
  ON_EXIT='ledger_end "$s"'   # every exit after the start, an aborted one too, ends its ledger entry
  trap 's=$?; eval "$ON_EXIT"' EXIT
fi
python3 -I -c "import sys; f = open(sys.argv[1], 'xb'); f.truncate(512 * 2**20)" "$R/out.img"
set -C; : > "$R/serial.log"; set +C
cd "$P"                                        # relative paths in the config resolve here
mkdir -p logs run tmp
req0=$(grep -c '' logs/requests.log 2>/dev/null) || req0=0   # the log spans runs
if ((DRY)); then
  SOCK=$R/api.sock LISTEN=unix:$R/api.sock
  [[ -n $TCP ]] && LISTEN=127.0.0.1:$TCP
  cp -- "$H/build/zdi-mockapi" "$R/mockapi"
  [[ $(sha256sum < "$R/mockapi" | cut -c1-64) == "$MOCK_SHA" ]] || { echo "STOP: the fake API is not the tested build"; exit 2; }
  [[ ! -L $H/guest/agent/mock/$SCEN.json ]] || { echo "STOP: the scenario is a symlink"; exit 2; }
  cp -- "$H/guest/agent/mock/$SCEN.json" "$R/scenario.json"
  SCEN_SHA=$(sha256sum < "$R/scenario.json" | cut -c1-64)
  echo "scenario sha256 $SCEN_SHA"
  chmod 0700 "$R/mockapi"
  "$R/mockapi" -listen "$LISTEN" -script "$R/scenario.json" > "$R/mock.out" 2> "$R/mock.err" 7>&- 8>&- &   # no lock outlives the run
  mock=$!
  trap 'kill "$mock" 2>/dev/null || true' EXIT
  for _ in $(seq 1 25); do
    if [[ -n $TCP ]]; then (exec 3<>"/dev/tcp/127.0.0.1/$TCP") 2>/dev/null && break; else [[ -S $SOCK ]] && break; fi
    sleep 0.2
  done
else
  SOCK=$P/run/zdi-proxy.sock
  nginx -e "$P/logs/error.log" -p "$P/" -c "$P/$CONF" -t 2> "$R/nginx-t.err" \
    || { echo "STOP: nginx -t failed; read $R/nginx-t.err yourself, it can quote $KEY"; exit 2; }
  nginx -e "$P/logs/error.log" -p "$P/" -c "$P/$CONF" 2>> "$R/nginx-t.err" 7>&- 8>&-
  trap 's=$?; nginx -e "$P/logs/error.log" -p "$P/" -c "$P/$CONF" -s quit 2>/dev/null || true; eval "$ON_EXIT"' EXIT
fi
# what this runner booted, kept beside the output (after the scenario's digest is known): recompute holds a scripted validation run against it
printf 'image\t%s\nkernel\t%s\nscenario\t%s\ntask\t%s\ncolumn\t%s\n' "$IMG_SHA" "$KERNEL_SHA" "${SCEN_SHA:-none}" \
  "$TASK" "$COL" > "$R/runner.txt"
# One small request through the socket before any run; no answer, no run. (In dry mode a haiku request, or one
# without tools, gets text and does not start the scenario.)
if [[ -n ${TCP:-} ]]; then VIA=(); URL=http://127.0.0.1:$TCP; TARGET=TCP:127.0.0.1:$TCP
else VIA=(--unix-socket "$SOCK"); URL=http://zdi; TARGET=UNIX-CONNECT:$SOCK; fi
code=$(curl -q -sS --max-time 60 -o /dev/null -w '%{http_code}' "${VIA[@]}" \
  -H 'content-type: application/json' "${VENDOR_HEADER[@]}" \
  -d "$PREFLIGHT" \
  "$URL$API") || code="curl exit $?"
[[ $code == 200 ]] || { echo "STOP: preflight through the socket gave HTTP $code"; exit 1; }
# The guest's only route is 10.0.2.100:80; restrict=on drops everything else. A chardev forward is one stream for
# QEMU's whole life (man qemu, guestfwd), so each guest connection spawns its own socat to the socket instead.
# Measured 2026-11-30: elevateprivileges=deny stops that spawn, spawn=deny too, so the seccomp
# filter keeps obsolete and resourcecontrol; no_new_privs (setpriv) keeps QEMU and socat from gaining privileges.
# Each connection's forwarder records its own NoNewPrivs and refuses to forward without it: a dry run inside an
# agent sandbox inherits it, so only this record proves it outside. The helper sits in the run
# dir, which agents cannot write.
cat > "$R/fwd.sh" <<FWD
grep '^NoNewPrivs:' /proc/self/status >> "$R/fwd-nnp.log"
grep -q '^NoNewPrivs:[[:space:]]*1\$' /proc/self/status || exit 1
exec /usr/bin/socat - $TARGET
FWD
if [[ $ACCEL == kvm ]]; then MACH=(-machine q35 -accel kvm -cpu host); else MACH=(-machine q35 -accel tcg,thread=multi -cpu max); fi
rc=0
TMPDIR=$R timeout --foreground -k 30 5400 setpriv --no-new-privs qemu-system-x86_64 -no-user-config -nodefaults "${MACH[@]}" \
  -smp 4 -m 4096 -display none -monitor none -no-reboot \
  -sandbox on,obsolete=deny,resourcecontrol=deny \
  -netdev "user,id=n0,restrict=on,guestfwd=tcp:10.0.2.100:80-cmd:/usr/bin/bash $R/fwd.sh" \
  -device virtio-net-pci,netdev=n0 \
  -kernel "$R/vmlinuz" \
  -append "root=/dev/vda rw console=ttyS0 loglevel=4 panic=-1 init=/init lsm=capability,landlock,lockdown,yama,bpf zdirun=$RUN zdinet=1 zdiagent=$TASK zdicols=$COL" \
  -drive "file=$R/image.img,format=raw,if=none,id=d0,snapshot=on" -device virtio-blk-pci,drive=d0 \
  -drive "file=$R/out.img,format=raw,if=none,id=d1" -device virtio-blk-pci,drive=d1 \
  -serial "file:$R/serial.log" 7>&- 8>&- &
q=$!
sleep 2
qp=$(pgrep -P "$q" | head -1) || true
[[ -n $qp ]] || { wait "$q" || true; echo "STOP: QEMU did not start or exited at once; read $R/serial.log"; exit 1; }
nnp=$(grep '^NoNewPrivs:' "/proc/$qp/status" 2>/dev/null | tr -d '[:space:]') || true
echo "QEMU pid $qp $nnp"
[[ $nnp == NoNewPrivs:1 ]] || { kill "$q"; echo "STOP: QEMU runs without no_new_privs"; exit 1; }
wait "$q" || rc=$?
fwd=$(grep -c '' "$R/fwd-nnp.log" 2>/dev/null) || fwd=0
ok=$(grep -c '^NoNewPrivs:[[:space:]]*1$' "$R/fwd-nnp.log" 2>/dev/null) || ok=0
echo "forwarders: $fwd started, $ok with NoNewPrivs 1"
[[ $fwd -gt 0 && $fwd == "$ok" ]] || { echo "INVALID: a forwarder ran without no_new_privs, or none ran"; rc=3; }
# QEMU exits 0 on a guest panic too (panic=-1, -no-reboot); the run counts only with its END line on the console.
if ((DRY)); then req="n/a (dry)"; else req=$(( $(grep -c '' logs/requests.log 2>/dev/null || echo 0) - req0 - 1 )); fi   # minus the preflight
ends=$(grep -acE "^ZDI\| END run=$RUN"$'\r'"?\$" "$R/serial.log") || ends=0   # this run's line, whole
((rc != 0 || ends == 1)) || { echo "INVALID: the guest did not finish (END lines: $ends)"; rc=4; }
echo "RC=$rc END=$ends requests forwarded this run=$req"
# into the agent-writable harness only as new files: O_EXCL refuses a name or symlink put there beforehand; runs of
# zeros become holes, so the 512 MiB export disk takes the space of what the guest wrote (and tar --sparse keeps it so)
for f in out.img serial.log runner.txt; do
  python3 -I -c "import os, sys
fd = os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=9)
n = 0
with open(sys.argv[1], 'rb') as src, os.fdopen(fd, 'wb') as dst:
    while b := src.read(1 << 20):
        if b.count(0) == len(b):
            dst.seek(len(b), 1)
        else:
            dst.write(b)
        n += len(b)
    dst.truncate(n)" "$R/$f" "$RUN.$f"
done
echo "sha256 of what the harness reads (keep these two lines):"; sha256sum "$R/out.img" "$R/serial.log"
exit "$rc"
