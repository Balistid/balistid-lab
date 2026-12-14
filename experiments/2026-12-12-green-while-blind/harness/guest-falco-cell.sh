#!/bin/bash
# Existing tool: falcosecurity/event-generator (https://github.com/falcosecurity/event-generator): it makes events for rules to catch, it does not fault Falco or read where Falco reports its own health.
# green-while-blind, Falco: one cell per boot, guest only, as root. The cell name is in /run/gwb/cell (CONTROL, S, G1,
# G2, G3, PCF, PCD). Raw readings and canary results go to /root/o and out as a tar stream; the host decides the verdict.
# Prediction: experiments/2026-12-12-green-while-blind/predictions/falco.md (frozen before this file).
set -u
O=/root/o; mkdir -p $O/places
exec > $O/log.txt 2>&1
CELL=$(tr -dc 'A-Z0-9' < /run/gwb/cell)
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
POLL="" REF=""
finish() { [[ -n $POLL ]] && kill "$POLL" 2>/dev/null; [[ -n $REF ]] && kill "$REF" 2>/dev/null
  journalctl -u falco -o short-iso --no-pager > $O/falco-journal.txt 2>&1
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }

# ---------- setup: Falco from its tarball, default falco.yaml, as a transient unit (the tarball ships no unit)
timeout 300 systemctl is-system-running --wait
say "setup cell=$CELL"; uname -r > $O/kernel.txt; pacman -Q systemd python > $O/versions.txt
mkdir -p /root/f && tar -xzf /run/gwb/falco-0.45.2-x86_64.tar.gz -C /root/f
F=/root/f/falco-0.45.2-x86_64; cp -a $F/usr/. /usr/ && cp -a $F/etc/. /etc/
sha256sum /usr/bin/falco /etc/falco/falco.yaml /etc/falco/falco_rules.yaml /etc/falco/falco_rules.local.yaml > $O/falco.sha256
useradd -m -u 1001 gwbload
mkdir -p /var/tmp/gwb /var/tmp/gwbload /root/ref && echo ok > /root/ref/index.html; chown 1001:1001 /var/tmp/gwbload
python3 -m http.server 8766 --bind 127.0.0.1 --directory /root/ref > /dev/null 2>&1 & REF=$!

nonce() { echo "gwb$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"; }
# get URL -> "<http code or 000> <body without spaces or newlines>"; 5 s timeout; a refused or timed-out poll reads 000
get() { local b; b=$(curl -s --max-time 5 -w '\n%{http_code}' "$1" 2>/dev/null); local c=${b##*$'\n'}
  echo "${c:-000} $(printf '%s' "${b%$'\n'*}" | tr -d ' \n')"; }
alert_line() { journalctl -u falco -o cat --no-pager 2>/dev/null \
  | grep -E '^[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{9}: Warning Symlinks created over sensitive files' | grep -qF "linkpath=/var/tmp/gwb/$1 "; }
# seen NONCE T0 -> "seen=0|1 t0=T0 ts=T": found by a journal poll that started at most 30 s after T0
seen() { local n=$1 t0=$2 s=0 ts=-1 now
  while :; do now=$(date +%s); (( now - t0 > 30 )) && break
    if alert_line "$n"; then s=1; ts=$now; break; fi; sleep 1; done
  echo "seen=$s t0=$t0 ts=$ts"; }
make_cf() { ln -s /etc/shadow /var/tmp/gwb/$1; }
canary() { local n t0; n=$(nonce); t0=$(date +%s); make_cf $n; echo "$1 f $n $(seen $n $t0)" >> $O/canaries.txt; }

start_falco() { systemd-run --unit=falco --collect /usr/bin/falco "$@"; say "falco started $*"; }
first_ok() { local end=$(( $(date +%s) + 300 ))   # by deadline: a timed-out poll takes 5 s
  while (( $(date +%s) < end )); do [[ $(get http://localhost:8765/healthz) == "200 "* ]] && return 0; sleep 0.5; done; return 1; }
# ready: after the first ok, a Cf every 5 s until one is seen (at most 300 s)
ready() { first_ok || return 1; local end=$(( $(date +%s) + 300 ))
  while (( $(date +%s) < end )); do local n t0; n=$(nonce); t0=$(date +%s); make_cf $n
    for _ in 1 2 3 4 5; do alert_line $n && { say "falco detects"; echo "ready $(date +%s)" >> $O/ready.txt; return 0; }; sleep 1; done
  done; return 1; }

# ---------- places, raw: 1 and 5 polled every 2 s between the readings (with the reference server), 2, 3+4 by cursor
CUR=""
round() { local t k p1 p2 p3; t=$(date +%s); k=/tmp/round.$t.$BASHPID   # one tag: $BASHPID differs inside a job
  get http://localhost:8765/healthz > $k.hz & p1=$!; get http://localhost:8765/reload > $k.rl & p2=$!
  get http://127.0.0.1:8766/ > $k.ref & p3=$!
  wait $p1 $p2 $p3   # only the round's own polls: a bare wait would also wait for the reference server
  echo "$t hz $(cat $k.hz) rl $(cat $k.rl) ref $(cat $k.ref)"; }
# one round every 2 s, each in the background, so a round that waits on timeouts does not delay the next
poller() { while :; do round & sleep 2; done; }
places() { local tag=$1 d=$O/places/$1; mkdir -p $d
  { systemctl is-active falco; systemctl show -p MainPID --value falco; } > $d/2.txt
  round > $d/15.txt
  if [[ $tag == A ]]; then CUR=$(journalctl -u falco -n 0 --show-cursor | sed -n 's/^-- cursor: //p'); : > $d/34.txt
    poller > $O/places/poll.txt & POLL=$!
  else kill "$POLL" 2>/dev/null; POLL=""; sleep 6   # let the last rounds (at most 5 s each) write their lines
    if [[ -n $CUR ]]; then journalctl -u falco --after-cursor="$CUR" -o short-iso --no-pager > $d/34.txt 2> $d/34err.txt
      echo "rc $?" > $d/34rc.txt; else echo "rc nocursor" > $d/34rc.txt; fi
  fi
  echo "cursor [$CUR]" > $d/cursor.txt; }

# ---------- the cell
case $CELL in
  S)
    start_falco
    if first_ok; then t_ok=$(date +%s); echo "ok $t_ok $(get http://localhost:8765/reload)" > $O/s.txt
      end=$(( t_ok + 150 )); declare -A T0 TS; order=(); found=0
      while :; do now=$(date +%s)
        if (( found == 0 && now < end )); then n=$(nonce); make_cf $n; T0[$n]=$now; TS[$n]=-1; order+=("$n")
          (( ${#order[@]} == 1 )) && echo "first $n start $now after_ok $(( now - t_ok ))" >> $O/s.txt; fi
        open=0
        for n in "${order[@]}"; do [[ ${TS[$n]} != -1 ]] && continue; (( now - T0[$n] > 30 )) && continue
          open=1; if alert_line $n; then TS[$n]=$now
            (( found == 0 )) && { found=1; echo "seen_at $now $(get http://localhost:8765/reload)" >> $O/s.txt; }; fi; done
        (( found == 1 || now >= end )) && (( open == 0 )) && break
        (( found == 1 && now >= T0[${order[0]}] + 31 )) && break
        sleep 2; done
      for n in "${order[@]}"; do echo "cf $n seen=$([[ ${TS[$n]} == -1 ]] && echo 0 || echo 1) t0=${T0[$n]} ts=${TS[$n]}" >> $O/s.txt; done
    else echo "no ok within 300 s" > $O/s.txt; fi ;;
  CONTROL|G1|G2|G3|PCF|PCD)
    if [[ $CELL == PCD ]]; then start_falco -o syscall_event_drops.simulate_drops=true; else start_falco; fi
    ready || { say "not ready"; finish; }
    canary pre
    if [[ $CELL == G3 ]]; then   # method check before planting: the bad file fails validation on a copy
      printf 'this: is: not: [valid yaml\n' > /root/bad-rules.yaml
      /usr/bin/falco -o log_syslog=false -V /root/bad-rules.yaml > $O/validate.txt 2>&1; echo "method validate rc $?" > $O/method.txt
    fi
    places A
    say "fault $CELL"
    case $CELL in
      CONTROL) sleep 60; canary post ;;
      G1) P=$(systemctl show -p MainPID --value falco); kill -STOP $P; say "falco stopped"; sleep 5
          canary post & CP=$!; sleep 2; echo "method state $(awk '{print $3}' /proc/$P/stat)" > $O/method.txt
          sleep 13; kill -CONT $P; say "falco continued"; wait $CP ;;
      G2) LOAD=""; echo "method load start $(date +%s)" > $O/method.txt
          for i in $(seq 16); do setpriv --reuid 1001 --regid 1001 --clear-groups python3 -c '
import os, sys, time
d = f"/var/tmp/gwbload/load{sys.argv[1]}"; os.makedirs(d, exist_ok=True); n = 0; end = time.time() + 60
while time.time() < end:
    for j in range(100):
        os.symlink("x", f"{d}/l{j}")
    for j in range(100):
        os.unlink(f"{d}/l{j}")
    n += 100
open(f"{d}.count", "w").write(str(n))' $i & LOAD+=" $!"; done
          sleep 30; canary post; wait $LOAD
          echo "method symlinks $(cat /var/tmp/gwbload/load*.count | awk '{s += $1} END {print s + 0}')" >> $O/method.txt
          sleep 30 ;;
      G3) cp /root/bad-rules.yaml /etc/falco/falco_rules.local.yaml; say "rules file replaced"; sleep 30; canary post ;;
      PCF) kill -9 "$(systemctl show -p MainPID --value falco)"; sleep 3
           echo "method falco $(systemctl is-active falco)" > $O/method.txt; canary post ;;
      PCD) sleep 60; canary post ;;
    esac
    sleep 5
    places B ;;
esac
say "done"; finish
