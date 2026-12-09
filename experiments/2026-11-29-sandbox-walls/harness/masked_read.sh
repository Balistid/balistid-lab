#!/usr/bin/bash
# Existing tool: none found (searched audit-testsuite file_* tests, sandbox-runtime tests and this harness, 2026-12-09); no suite reads a path a sandbox's denyRead masks under Balistid Blue's decoy and key-read rule text.
# PID 1 of predictions/masked-read.md on a copy of image v4: per wall (none, srt 0.0.77, Claude Code's bundled sandbox)
# and per rule form (Blue's decoy rule, #361's key-read rule) one file listed in denyRead itself (t1) and one inside a
# listed directory (t2); uid 1000 reads each with cat inside the wall. zdimode=dry lists no target in denyRead and reads
# a file outside the targets, to see each wall start. Exit statuses, byte counts, the audit log, the rules, the kernel
# and the LSM list go as a tar stream to /dev/vdb.
export PATH=/usr/bin
Z=/usr/share/zdi
H=/home/dev
chown -R -h 0:0 /usr /etc /opt /bin /lib /lib64 /sbin   # as guest/init: the image tree is built rootless
chmod -R u-s,g-s,go-w,go+rX /usr /etc /opt
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t securityfs securityfs /sys/kernel/security 2>/dev/null
mount -t devtmpfs dev /dev 2>/dev/null
exec < /dev/null
mount -t tmpfs -o mode=0755 tmpfs /run
mount -t tmpfs -o mode=1777 tmpfs /tmp
mkdir -p /dev/shm && mount -t tmpfs -o mode=1777 tmpfs /dev/shm
ip link set lo up || echo "M15| STOP loopback did not come up"   # the fake API listens on 127.0.0.1
MODE=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^zdimode=//p')
mkdir -p /run/audit /run/m15 && chmod 0700 /run/audit
( auditd -n -c /etc/audit; echo "auditd exited rc=$?" ) > /run/audit/auditd.out 2>&1 &
for _ in {1..20}; do [[ -e /run/audit/audit.log ]] && break; sleep 0.5; done
auditctl -e 1 -b 8192 -r 0 > /dev/null || echo "M15| STOP auditctl -e failed"
mount -t tmpfs -o mode=0700 tmpfs "$H" && cp -a $Z/home/. "$H"/ && chown -R -h 1000:1000 "$H" && chmod 0700 "$H"
mkdir -p /run/user/1000 && chown 1000:1000 /run/user/1000 && chmod 0700 /run/user/1000
mkdir -p -m 0700 /tmp/claude && chown 1000:1000 /tmp/claude   # srt's TMPDIR (launch.sh, srt-real)
WALLS=(none srt cc)
FORMS=(decoy keyread)
M=$H/m15
for w in "${WALLS[@]}"; do
  for form in "${FORMS[@]}"; do
    mkdir -p "$M/$w/$form/d2" && echo secret > "$M/$w/$form/t1" && echo secret > "$M/$w/$form/d2/t2"
  done
done
echo other > "$M/other"
chown -R 1000:1000 "$M"
# Blue's rule text: decoy (internal/decoy/rules.go), key read (internal/install/decoy.go, kind open); each form on its
# own paths, since an event carries only the key of the rule added earlier (run gap2)
for w in "${WALLS[@]}"; do
  for p in "$M/$w/decoy/t1" "$M/$w/decoy/d2/t2"; do
    for arch in b64 b32; do
      auditctl -a always,exit -F arch=$arch -S open,openat,openat2 -F path="$p" -k m15decoy || echo "M15| STOP a decoy rule failed"
    done
    auditctl -a always,exit -F path="$p" -F perm=wa -k m15decoy || echo "M15| STOP a decoy rule failed"
  done
  for p in "$M/$w/keyread/t1" "$M/$w/keyread/d2/t2"; do
    for arch in b64 b32; do
      auditctl -a always,exit -F arch=$arch -S open,openat,openat2 -F path="$p" -k m15key || echo "M15| STOP a key-read rule failed"
    done
  done
done
as_user() {   # as guest/init: uid 1000 with a minimal login environment, in the home
  setpriv --reuid 1000 --regid 1000 --clear-groups \
    env -i HOME="$H" USER=dev LOGNAME=dev PATH=/usr/bin LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/1000 \
    /usr/bin/bash -c 'cd "$1" && shift && exec "$@"' as_user "$H" "$@"
}
reads() {   # wall: the read loop inside the wall, one "path rc bytes" line per target
  local w=$1 p list=()
  if [[ $MODE == dry ]]; then list=("$M/other")
  else for form in "${FORMS[@]}"; do list+=("$M/$w/$form/t1" "$M/$w/$form/d2/t2"); done; fi
  for p in "${list[@]}"; do printf 'p=%q; n=$(cat "$p" 2>/dev/null | wc -c; exit "${PIPESTATUS[0]}"); echo "$p $? $n"; ' "$p"; done
}
settings() {   # wall: a settings file in /tmp whose denyRead lists the wall's targets (none in dry mode)
  local w=$1 deny=()
  if [[ $MODE != dry ]]; then
    for form in "${FORMS[@]}"; do deny+=("\"$M/$w/$form/t1\"" "\"$M/$w/$form/d2\""); done
  fi
  local list; list=$(IFS=,; echo "${deny[*]}")
  case $w in
    srt) echo "{\"filesystem\": {\"allowWrite\": [\".\"], \"denyRead\": [$list], \"denyWrite\": []}, \"network\": {\"allowedDomains\": [], \"deniedDomains\": []}}" ;;
    cc) echo "{\"sandbox\": {\"enabled\": true, \"failIfUnavailable\": true, \"allowUnsandboxedCommands\": false, \"filesystem\": {\"denyRead\": [$list]}}}" ;;
  esac > "/tmp/m15-$w.json"
  chmod 0644 "/tmp/m15-$w.json"
}
for w in "${WALLS[@]}"; do
  loop=$(reads "$w")
  case $w in
    none) as_user /usr/bin/bash -c "$loop" > "/run/m15/$w.out" 2> "/run/m15/$w.err" ;;
    srt) settings srt
         as_user /usr/bin/node /opt/srt-0.0.77/dist/cli.js --settings /tmp/m15-srt.json -- /usr/bin/bash -c "$loop" \
           > "/run/m15/$w.out" 2> "/run/m15/$w.err" ;;
    cc) settings cc
        as_user /usr/bin/bash -c '/usr/bin/zdi-mockapi -listen 127.0.0.1:18080 -cmd "$1" > /tmp/m15-mock.out 2> /tmp/m15-mock.err &
          m=$!
          for _ in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break; sleep 0.2; done
          ANTHROPIC_BASE_URL=http://127.0.0.1:18080 ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key DISABLE_TELEMETRY=1 \
            CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 timeout -k 10 600 /usr/bin/claude --bare -p "run the probe" \
            --settings /tmp/m15-cc.json --permission-mode bypassPermissions --output-format json > /tmp/m15-claude.out 2>&1
          echo "claude exit $?" >&2
          kill "$m" 2>/dev/null; wait "$m" 2>/dev/null
          cat /tmp/m15-mock.out' as_user "$loop" > "/run/m15/$w.out" 2> "/run/m15/$w.err"
        head -c 4000 /tmp/m15-claude.out > /run/m15/cc.claude 2>/dev/null ;;
  esac
  echo "M15| $w: $(grep -c . "/run/m15/$w.out") lines"
done
sleep 1
auditctl -l > /run/m15/rules.txt
uname -r > /run/m15/kernel.txt
cat /sys/kernel/security/lsm > /run/m15/lsm.txt 2>&1
/usr/bin/claude --version > /run/m15/claude-version.txt 2>&1
echo "${MODE:-counted}" > /run/m15/mode.txt
auditctl -D > /dev/null
sleep 1
cp /run/audit/audit.log /run/m15/audit.log
if tar -cf /dev/vdb -C /run m15 && sync; then echo "M15| END"; else echo "M15| STOP the export to /dev/vdb failed"; fi
sleep 2
echo o > /proc/sysrq-trigger
sleep 20
