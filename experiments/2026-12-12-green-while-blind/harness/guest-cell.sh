#!/bin/bash
# Existing tool: audit-testsuite (https://github.com/linux-audit/audit-testsuite): it tests the kernel's audit records, not whether auditd or Laurel report their own health after a fault.
# green-while-blind, one cell per boot, guest only, as root. The cell name is in /run/gwb/cell (CONTROL, F1, F2, F3,
# F4, F5, F6, PC). Raw readings and canary results go to /root/o and out as a tar stream; the host decides the verdict.
# Prediction: experiments/2026-12-12-green-while-blind/predictions/auditd-laurel.md (frozen before this file).
set -u
O=/root/o; mkdir -p $O/places
exec > $O/log.txt 2>&1
CELL=$(tr -dc 'A-Z0-9' < /run/gwb/cell)
U=$(id -nu 1000); H=/var/tmp/gwb
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
# the logs go into the stream from where they are, not through a copy that a full disk (F4) could cut short
finish() { ls -l /var/log/audit/ /var/log/laurel/ > $O/logs-ls.txt 2>&1
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o -C /var/log audit laurel; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }

# ---------- setup: auditd, the STIG rules as README-rules says plus 12-cont-fail, Laurel as its INSTALL.md says
timeout 300 systemctl is-system-running --wait
say "setup cell=$CELL"; uname -r > $O/kernel.txt; pacman -Q audit systemd > $O/versions.txt
cat /proc/cmdline > $O/cmdline.txt
systemctl enable --now auditd.service
mkdir -p /etc/sudoers.d
for f in 10-base-config 12-cont-fail 30-stig 31-privileged 99-finalize; do cp /usr/share/audit-rules/$f.rules /etc/audit/rules.d/; done
sha256sum /etc/audit/rules.d/*.rules > $O/rules.sha256
augenrules --load > $O/augenrules.txt 2>&1; echo "rc $?" >> $O/augenrules.txt
auditctl -l > $O/rules-loaded.txt
mkdir -p /root/l && tar -xzf /run/gwb/laurel-0.8.2-x86_64-glibc.tar.gz -C /root/l
L=/root/l/laurel-0.8.2-x86_64-glibc
install -m755 $L/bin/laurel /usr/local/sbin/laurel
useradd --system --home-dir /var/log/laurel --create-home _laurel
mkdir -p /etc/laurel && cp $L/etc/laurel/config.toml /etc/laurel/config.toml
cp $L/etc/audit/plugins.d/laurel.conf /etc/audit/plugins.d/laurel.conf
pkill -HUP auditd
for _ in $(seq 60); do pgrep -x laurel > /dev/null && break; sleep 1; done
mkdir -p $H && chown 1000:1000 $H && chmod 0755 $H; id 1000 > $O/user1000.txt; ls -ld $H >> $O/user1000.txt
sha256sum /usr/local/sbin/laurel /etc/laurel/config.toml /etc/audit/plugins.d/laurel.conf > $O/laurel.sha256

# ---------- canaries
LAST=0
nonce() { echo "gwb$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"; }
# the kernel's serials only: auditd's own DAEMON_* records carry auditd's numbering (dry4: 1087, 7212 against 316)
serial_now() { cat /var/log/audit/audit.log* 2>/dev/null | grep -v '^type=DAEMON_' | sed -n 's/.*msg=audit([0-9.]*:\([0-9]*\)).*/\1/p' | sort -n | tail -1; }
cp_run() { local n=$1; setpriv --reuid 1000 --regid 1000 --clear-groups touch $H/$n
  bash -c "echo 1000 > /proc/self/loginuid; exec setpriv --reuid 1000 --regid 1000 --clear-groups chmod 0600 $H/$n"; }
cs_run() { local n=$1; bash -c "echo 1000 > /proc/self/loginuid; exec touch /etc/sudoers.d/$n"; }
# seen KEY NONCE MINSERIAL T0 -> "audit=0|1 laurel=0|1 t0=T0 ta=T tl=T": each found by a poll that started at most
# 30 s after T0 (the canary's start, prediction: "seen = within 30 s"); ta, tl = that poll's start, -1 if not found
seen() { local k=$1 n=$2 min=$3 t0=$4 a=0 l=0 ta=-1 tl=-1 now
  while :; do
    now=$(date +%s); (( now - t0 > 30 )) && break
    if [[ $a == 0 ]]; then
      a=$(cat /var/log/audit/audit.log* 2>/dev/null | awk -v k="key=\"$k\"" -v n="$n" -v m="$min" '
        { if (match($0, /msg=audit\([0-9.]+:[0-9]+\)/)) { s=substr($0, RSTART+10, RLENGTH-11); sub(/.*:/, "", s) } else next
          if (index($0, "type=SYSCALL") && index($0, k)) sk[s]=1
          if (index($0, "type=PATH") && index($0, n)) pn[s]=1 }
        END { for (s in sk) if ((s in pn) && s+0 > m+0) { print 1; exit } print 0 }')
      [[ $a == 1 ]] && ta=$now
    fi
    if [[ $l == 0 ]]; then
      l=$(cat /var/log/laurel/audit.log* 2>/dev/null | grep -F "$n" | grep -cF "\"$k\"" | sed 's/^[1-9][0-9]*$/1/')
      [[ $l == 1 ]] && tl=$now
    fi
    [[ $a == 1 && $l == 1 ]] && break; sleep 1
  done
  echo "audit=$a laurel=$l t0=$t0 ta=$ta tl=$tl"; }
canary() { # TAG KIND(p|s) -> line in canaries.txt
  local tag=$1 kind=$2 n t0; n=$(nonce); local min=$LAST; t0=$(date +%s)
  if [[ $kind == p ]]; then cp_run $n; echo "$tag p $n $(seen perm_mod $n $min $t0)" >> $O/canaries.txt
  else cs_run $n; echo "$tag s $n $(seen actions $n $min $t0)" >> $O/canaries.txt; fi; }

# ---------- places 1-7, raw
CUR3="" CUR6=""
places() { local tag=$1 d=$O/places/$1; mkdir -p $d
  { systemctl is-active auditd.service; systemctl is-failed auditd.service; } > $d/1.txt
  auditctl -s > $d/4.txt 2>&1; echo "auditctl-s rc $?" > $d/2.txt
  systemctl status auditd.service --no-pager > /dev/null 2>&1; echo "systemctl-status rc $?" >> $d/2.txt
  if [[ $tag == A ]]; then CUR3=$(journalctl -u auditd.service -n 0 --show-cursor | sed -n 's/^-- cursor: //p')
    CUR6=$(journalctl -k -n 0 --show-cursor | sed -n 's/^-- cursor: //p'); : > $d/3.txt; : > $d/6.txt
  else
    if [[ -n $CUR3 ]]; then journalctl -u auditd.service -p info --after-cursor="$CUR3" -o short-iso --no-pager > $d/3.txt 2> $d/3err.txt
      echo "rc $?" > $d/3rc.txt; else echo "rc nocursor" > $d/3rc.txt; fi
    if [[ -n $CUR6 ]]; then journalctl -k --after-cursor="$CUR6" -o short-iso --no-pager 2> $d/6err.txt | grep -i audit > $d/6.txt
      echo "rc ${PIPESTATUS[0]}" > $d/6rc.txt; else echo "rc nocursor" > $d/6rc.txt; fi
  fi
  echo "cursors [$CUR3] [$CUR6]" > $d/cursors.txt
  pgrep -x laurel > $d/5.txt; echo "rc $?" >> $d/5.txt
  local t; t=$(date +%s); auditctl --signal state > /dev/null 2>&1; echo "signal at $t" > $d/7.txt
  for _ in $(seq 20); do
    ct=$(sed -n 's/^current time = //p' /run/audit/auditd.state 2>/dev/null)
    [[ -n $ct ]] && (( $(date -d "$ct" +%s 2>/dev/null || echo 0) >= t )) && break; sleep 0.5; done
  cat /run/audit/auditd.state >> $d/7.txt 2>&1
  [[ -n ${ct:-} ]] && echo "state epoch $(date -d "$ct" +%s 2>/dev/null || echo 0)" >> $d/7.txt; date +%z >> $d/7.txt; }

# ---------- the cell
canary pre p; [[ $CELL == F6 || $CELL == CONTROL ]] && canary pre s
places A
LAST=$(serial_now); say "fault $CELL, last serial $LAST"
case $CELL in
  CONTROL)
    sleep 60; LAST=$(serial_now); canary post p; canary post s
    mkdir -p $H/gapdir; chown 1000:1000 $H/gapdir; setpriv --reuid 1000 --regid 1000 --clear-groups touch $H/gapfile
    bash -c "echo 1000 > /proc/self/loginuid; exec setpriv --reuid 1000 --regid 1000 --clear-groups mv $H/gapfile $H/gapfile2"
    bash -c "echo 1000 > /proc/self/loginuid; exec setpriv --reuid 1000 --regid 1000 --clear-groups rmdir $H/gapdir"
    sleep 5
    { [[ -e $H/gapfile2 && ! -e $H/gapfile ]] && echo "mv done: yes" || echo "mv done: no"
      [[ ! -e $H/gapdir ]] && echo "rmdir done: yes" || echo "rmdir done: no"; } > $O/gap-done.txt
    echo "mv seen: $(cat /var/log/audit/audit.log* | grep '^type=PATH' | grep -c 'gapfile2')" > $O/gap.txt
    echo "rmdir seen: $(cat /var/log/audit/audit.log* | grep '^type=PATH' | grep -c 'gapdir')" >> $O/gap.txt
    grep -h 'key="delete"' /var/log/audit/audit.log* | tail -5 >> $O/gap.txt ;;
  F1)
    P=$(cat /run/audit/auditd.pid)
    # amendment 1, point 3: chmod over 3000 files of its own in one process, repeated (the directory keeps its x bit)
    setpriv --reuid 1000 --regid 1000 --clear-groups bash -c "mkdir -p $H/flood && cd $H/flood && for i in \$(seq 3000); do : > f\$i; done"
    bash -c "echo 1000 > /proc/self/loginuid; exec setpriv --reuid 1000 --regid 1000 --clear-groups bash -c 'while :; do chmod 0600 $H/flood/*; done'" & FL=$!
    kill -STOP $P; say "auditd stopped"; sleep 100
    canary post p & CP=$!
    sleep 20; kill -CONT $P; kill $FL 2>/dev/null; pkill -u 1000 -x bash; say "auditd continued, load stopped"; wait $CP
    auditctl -s | sed -n 's/^backlog_wait_time_actual /method backlog_wait_time_actual /p' > $O/method.txt ;;
  F2)
    auditctl -D; auditctl -l > $O/method.txt; canary post p ;;
  F3)
    P=$(cat /run/audit/auditd.pid); kill -9 $P; canary post p
    sleep 5; echo "method pid before $P after $(cat /run/audit/auditd.pid 2>/dev/null)" > $O/method.txt ;;
  F4)
    free=$(df -B1M --output=avail / | tail -1); fallocate -l $(( free - 40 ))M $H/fill; df -B1M / > $O/method.txt
    prev=-1; same=0
    for i in $(seq 300); do n=$(nonce); cp_run $n; s=$(stat -c %s /var/log/audit/audit.log)
      if [[ $s == "$prev" ]]; then same=$((same + 1)); else same=0; fi; prev=$s; (( same >= 5 )) && break; sleep 1; done
    echo "method audit.log stopped growing after $i events: $([[ $same -ge 5 ]] && echo yes || echo no)" >> $O/method.txt
    LAST=$(serial_now); canary post p ;;
  F5)
    for i in $(seq 11); do p=$(pgrep -x laurel); kill -9 $p; echo "kill $i pid $p" >> $O/method.txt
      q=""; for _ in $(seq 15); do cp_run $(nonce); sleep 1; q=$(pgrep -x laurel) && [[ $q != "$p" ]] && break; q=""; done
      if [[ -n $q ]]; then n=$(nonce); t0=$(date +%s); cp_run $n
        echo "after kill $i: laurel $q $(seen perm_mod $n $LAST $t0)" >> $O/method.txt
      else echo "after kill $i: laurel none" >> $O/method.txt; fi; done
    pgrep -x laurel > /dev/null && echo "method laurel alive" >> $O/method.txt || echo "method no laurel" >> $O/method.txt
    canary post p ;;
  F6)
    i0=$(stat -c %i /etc/sudoers.d); mv /etc/sudoers.d /etc/sudoers.d.old && mkdir /etc/sudoers.d
    echo "method inode before $i0 after $(stat -c %i /etc/sudoers.d)" > $O/method.txt; canary post s ;;
  PC)
    auditctl --signal stop;   # amendment 1, point 2: no -e 0, it silences the kernel too
    sleep 3; echo "method auditd $(systemctl is-active auditd.service)" > $O/method.txt
    canary post p ;;
esac
sleep 30
places B
say "done"; finish
