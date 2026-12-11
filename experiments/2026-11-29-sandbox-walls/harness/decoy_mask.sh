#!/usr/bin/bash
# Existing tool: none found (searched sandbox-runtime's tests, agent-tripwire, audit-testsuite and this harness, 2026-12-11); none reads a fake file that a sandbox mounts over a denied path under an audit rule on that fake file.
# PID 1 of predictions/decoy-mask.md on a copy of image v4, after harness/masked_read.sh:
# one cat per target by uid 1000, with its message kept; Blue's decoy rule text on every real target (m17real) and
# every fake file (m17fake), then one diagnostic rule on cat's opens (m17cat). zdimode=dry masks nothing and reads a
# file outside the targets. Outputs, audit log and its status, rules, mounts, kernel go as a tar stream to /dev/vdb.
export PATH=/usr/bin
Z=/usr/share/zdi
H=/home/dev
chown -R -h 0:0 /usr /etc /opt /bin /lib /lib64 /sbin   # as guest/init: the image tree is built rootless
chmod -R u-s,g-s,go-w,go+rX /usr /etc /opt
fail() { echo "M17| STOP $1"; sync; echo o > /proc/sysrq-trigger; sleep 20; exit 1; }   # a technical failure never ends in END
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t securityfs securityfs /sys/kernel/security 2>/dev/null
mount -t devtmpfs dev /dev 2>/dev/null
exec < /dev/null
mount -t tmpfs -o mode=0755 tmpfs /run || fail "no tmpfs on /run"
mount -t tmpfs -o mode=1777 tmpfs /tmp || fail "no tmpfs on /tmp"
mkdir -p /dev/shm && mount -t tmpfs -o mode=1777 tmpfs /dev/shm
ip link set lo up || fail "loopback did not come up"   # the fake API listens on 127.0.0.1
MODE=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^zdimode=//p')
OUT=/run/m17
mkdir -p /run/audit $OUT && chmod 0700 /run/audit
sha256sum "$0" /zdi-opens.go > $OUT/harness.txt || fail "no sha256 of the harness"
( auditd -n -c /etc/audit; echo "auditd exited rc=$?" ) > /run/audit/auditd.out 2>&1 &
AUDITD=$!   # the subshell ends when auditd does (the image has no pgrep)
for _ in {1..20}; do [[ -e /run/audit/audit.log ]] && break; sleep 0.5; done
auditctl -e 1 -b 8192 -r 0 > /dev/null || fail "auditctl -e failed"
mount -t tmpfs -o mode=0700 tmpfs "$H" || fail "no tmpfs on the home"
cp -a $Z/home/. "$H"/ && chown -R -h 1000:1000 "$H" && chmod 0700 "$H"
mkdir -p /run/user/1000 && chown 1000:1000 /run/user/1000 && chmod 0700 /run/user/1000
mkdir -p -m 0700 /tmp/claude && chown 1000:1000 /tmp/claude   # srt's TMPDIR (launch.sh, srt-real)
M=$H/m17
declare -A READS=(   # wall: its targets, relative to $M
  [none]="none/real fakes/none" [bnull]="bnull/real" [bfake]="bfake/real" [breopen]="breopen/real"
  [srt]="srt/t1 srt/d2/t2" [cc]="cc/t1 cc/d2/t2" [ccmask]="ccmask/real")
WALLS=(none bnull bfake breopen srt cc ccmask)
REAL=(none/real bnull/real bfake/real breopen/real srt/t1 srt/d2/t2 cc/t1 cc/d2/t2 ccmask/real)
FAKE=(fakes/none fakes/bfake fakes/breopen)
for f in "${REAL[@]}"; do mkdir -p "$M/${f%/*}" && echo "the real file" > "$M/$f"; done
for f in "${FAKE[@]}"; do   # the shape of an AWS profile; no key-shaped string, since the result is published
  mkdir -p "$M/${f%/*}" && printf '[default]\naws_access_key_id = EXAMPLE-NOT-A-KEY\n' > "$M/$f"
done
echo other > "$M/other"
mkdir -p "$M/watch" && for f in self start real; do echo x > "$M/watch/$f"; done   # for the watcher only, under no rule
chown -R 1000:1000 "$M"
decoy_rules() {   # path, key: Blue's rule text (internal/decoy/rules.go)
  local arch
  for arch in b64 b32; do
    auditctl -a always,exit -F arch=$arch -S open,openat,openat2 -F path="$1" -k "$2" || fail "a rule on $1 failed"
  done
  auditctl -a always,exit -F path="$1" -F perm=wa -k "$2" || fail "a rule on $1 failed"
}
for f in "${REAL[@]}"; do decoy_rules "$M/$f" m17real; done
for f in "${FAKE[@]}"; do decoy_rules "$M/$f" m17fake; done
# last, since an event carries only the key of the rule added earlier (run gap2)
auditctl -a always,exit -F arch=b64 -S open,openat,openat2 -F exe=/usr/bin/cat -k m17cat || fail "the diagnostic rule failed"
as_user() {   # as guest/init: uid 1000 with a minimal login environment, in the home
  setpriv --reuid 1000 --regid 1000 --clear-groups \
    env -i HOME="$H" USER=dev LOGNAME=dev PATH=/usr/bin LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/1000 \
    /usr/bin/bash -c 'cd "$1" && shift && exec "$@"' as_user "$H" "$@"
}
# the image has no base64 or od, so the shell prints what cat wrote as hex (the contents are ASCII)
HEX='hex() { local i; for ((i = 0; i < ${#1}; i++)); do printf "%02x" "'"'"'${1:i:1}"; done; }; '
DETOUR='const fs = require("fs"), fd = fs.openSync(process.argv[1], 0x200000);
const r = require("child_process").spawnSync("/usr/bin/cat", ["/proc/self/fd/3"], {stdio: ["ignore", "pipe", "pipe", fd]});
process.stdout.write(String(r.stdout) + r.stderr + "rc=" + r.status);'
reads() {   # wall: one "R path hex(what cat wrote, its message, rc=status)" line per target, each read once
  local p list
  read -ra list <<< "${READS[$1]}"
  [[ $MODE == dry ]] && list=(other)
  printf %s "$HEX"
  if [[ $1 == breopen ]]; then   # the detour: node opens the path O_PATH (it cannot read through that), cat reopens it
    printf 'p=%q; o=$(/usr/bin/node -e %q "$p" 2>&1); echo "R $p $(hex "$o")"; ' "$M/${list[0]}" "$DETOUR"
    return
  fi
  for p in "${list[@]}"; do
    printf 'p=%q; o=$(cat "$p" 2>&1; echo "rc=$?"); echo "R $p $(hex "$o")"; ' "$M/$p"
  done
}
claude_run() {   # settings file, read loop: one Bash call asked by the image's fake API, as in masked_read.sh
  as_user /usr/bin/bash -c '/usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -cmd "$2" > /tmp/m17-mock.out 2> /tmp/m17-mock.err &
    m=$!
    for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
    ANTHROPIC_BASE_URL=http://127.0.0.1:18080 ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key DISABLE_TELEMETRY=1 \
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 timeout -k 10 600 /usr/bin/claude --bare -p "run the probe" \
      --settings "$1" --permission-mode bypassPermissions --output-format json > /tmp/m17-claude.out 2>&1
    echo "wall exit $?" >&2
    kill "$m" 2>/dev/null; wait "$m" 2>/dev/null
    cat /tmp/m17-mock.out' as_user "$1" "$2"
}
# question 3: an inotify watcher outside every sandbox, as uid 1000, built here from its source by the image's Go
as_user env CGO_ENABLED=0 GOTOOLCHAIN=local GOCACHE=/tmp/m17-gocache /usr/bin/go build -o /tmp/m17-opens /zdi-opens.go \
  > $OUT/opens-build.txt 2>&1 || fail "the watcher did not build"
as_user /tmp/m17-opens "${FAKE[@]/#/$M/}" "$M/watch/self" "$M/watch/start" > $OUT/opens.txt 2>&1 &
for _ in {1..40}; do grep -q '^ready' $OUT/opens.txt && break; sleep 0.25; done
grep -q '^ready' $OUT/opens.txt || fail "the watcher is not ready"
: < "$M/watch/self"   # an open outside every sandbox: the watcher must report it
box='"enabled": true, "failIfUnavailable": true, "allowUnsandboxedCommands": false'
deny() { [[ $MODE == dry ]] || echo "\"$M/$1/t1\", \"$M/$1/d2\""; }
mask() { [[ $MODE == dry ]] || echo "{\"path\": \"$M/ccmask/real\", \"mode\": \"mask\"}"; }
echo "{\"filesystem\": {\"allowWrite\": [\".\"], \"denyRead\": [$(deny srt)], \"denyWrite\": []}, \"network\": {\"allowedDomains\": [], \"deniedDomains\": []}}" > /tmp/m17-srt.json
echo "{\"sandbox\": {$box, \"filesystem\": {\"denyRead\": [$(deny cc)]}}}" > /tmp/m17-cc.json
echo "{\"sandbox\": {$box, \"credentials\": {\"files\": [$(mask)]}}}" > /tmp/m17-ccmask.json
chmod 0644 /tmp/m17-*.json
bw=(/usr/bin/bwrap --ro-bind / / --dev /dev --proc /proc --unshare-pid --die-with-parent)
# a sandbox start that mounts a watched file over a denied path and reads nothing: it must stay silent
as_user "${bw[@]}" --ro-bind "$M/watch/start" "$M/watch/real" -- /usr/bin/true; echo "start exit $?" > $OUT/opens-start.txt
for w in "${WALLS[@]}"; do
  loop=$(reads "$w")
  over=()
  [[ $MODE != dry && $w == bnull ]] && over=(--ro-bind /dev/null "$M/bnull/real")
  [[ $MODE != dry && ($w == bfake || $w == breopen) ]] && over=(--ro-bind "$M/fakes/$w" "$M/$w/real")   # srt's form of a credential mask
  {
  echo "wall start $EPOCHREALTIME" >&2   # an event outside its wall's time is not that wall's read
  case $w in
    none) as_user /usr/bin/bash -c "$loop"; echo "wall exit $?" >&2 ;;
    bnull|bfake|breopen) as_user "${bw[@]}" "${over[@]}" -- /usr/bin/bash -c "$loop"; echo "wall exit $?" >&2 ;;
    srt) as_user /usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /tmp/m17-srt.json -- /usr/bin/bash -c "$loop"
         echo "wall exit $?" >&2 ;;
    cc|ccmask) claude_run "/tmp/m17-$w.json" "$loop" ;;
  esac
  echo "wall end $EPOCHREALTIME" >&2
  } > "$OUT/$w.out" 2> "$OUT/$w.err"
  [[ $w == cc* ]] && head -c 4000 /tmp/m17-claude.out > "$OUT/$w.claude"
  echo "M17| $w: $(grep -c '^R ' "$OUT/$w.out") reads"
done
: < "$M/watch/self"   # again after the last read: a watcher that died would else look like silence
sleep 1
auditctl -s > $OUT/status.txt || fail "auditctl -s failed"   # its lost count must be 0
auditctl -l > $OUT/rules.txt
for f in "${REAL[@]}" "${FAKE[@]}"; do stat -c '%n %Hd:%Ld:%i %s' "$M/$f"; done > $OUT/inodes.txt
stat -f -c %T "$M" > $OUT/fstype.txt
uname -r > $OUT/kernel.txt
cat /sys/kernel/security/lsm > $OUT/lsm.txt 2>&1
/usr/bin/claude --version > $OUT/claude-version.txt 2>&1
echo "${MODE:-counted}" > $OUT/mode.txt
auditctl -D > /dev/null || fail "the rules were not removed"
sleep 1
kill -0 "$AUDITD" 2>/dev/null || fail "auditd did not live to the end"
cp /run/audit/audit.log $OUT/audit.log || fail "no audit log"
tar -cf /dev/vdb -C /run m17 && sync || fail "the export to /dev/vdb failed"
echo "ZDI| END run=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^zdirun=//p')"   # the one completion line run_vm.sh accepts
sleep 2
echo o > /proc/sysrq-trigger
sleep 20
