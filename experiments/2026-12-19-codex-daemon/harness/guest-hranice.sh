#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes, but it is not in the image; this script reads /proc on a timer, like guest-cdw.sh.
# Boundary check (19 Dec): one boot, no network device, as root in the guest. Installs the Codex version named in
# /run/gwb/cell, runs one 180 s interactive session without a login, watches 5 more minutes whether the daemon
# (app-server --listen) and its control socket appear, writes one status line a minute to the serial console, and
# writes the answer to /root/o/answer.txt. Fails loudly (FAIL.txt, console) if the TUI never ran.
set -u
O=/root/o; mkdir -p $O
exec > $O/log.txt 2>&1
V=$(tr -dc '0-9.' < /run/gwb/cell)
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null; [[ -n ${BEAT:-} ]] && kill "$BEAT" 2>/dev/null
  mkdir -p $O/codex-logs; cp -a $H/.codex/logs_2.sqlite* $H/.codex/log $O/codex-logs/ 2>/dev/null
  find $H/.codex -maxdepth 3 -printf '%y %s %P\n' > $O/codex-tree.txt 2>/dev/null
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "cdw FAIL: $*" > /dev/console; finish; }
say "setup version=$V"
[[ $V =~ ^0\.17[34]\.0$ ]] || fail "unknown version '$V'"
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch
[[ -d /home/dev && $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || fail "uid 1000 is not dev in /home/dev"
ip -o link > $O/links.txt

tar -xJf /run/gwb/node-v22.24.0-linux-x64.tar.xz -C /usr/local --strip-components=1; echo "node rc $?" > $O/install.txt
export PATH=/usr/local/bin:$PATH
npm install -g --offline --no-audit --no-fund --omit=optional "/run/gwb/codex-$V.tgz" >> $O/install.txt 2>&1
echo "npm rc $?" >> $O/install.txt
W=$(npm root -g)/@openai/codex; P=$W/node_modules/@openai/codex-linux-x64
mkdir -p "$P" && tar -xzf "/run/gwb/codex-$V-linux-x64.tgz" -C "$P" --strip-components=1; echo "platform rc $?" >> $O/install.txt
"${AS[@]}" bash -c 'codex --version' > $O/version.txt 2>&1
grep -q "$V" $O/version.txt || fail "codex --version does not say $V"
"${AS[@]}" bash -c 'mkdir -p ~/proj'

daemon_up() { pgrep -u 1000 -f 'app-server --listen' > /dev/null && [[ -S $H/.codex/app-server-control/app-server-control.sock ]]; }
( while true; do
    echo "cdw $(date -u +%T) v=$V tui=$(pgrep -u 1000 -fc 'bin/codex$|codex-linux-x64.*/codex$') daemon=$(pgrep -u 1000 -fc 'app-server --listen')" \
      "socket=$([[ -S $H/.codex/app-server-control/app-server-control.sock ]] && echo 1 || echo 0) codex_kb=$(du -sk $H/.codex 2>/dev/null | cut -f1)" > /dev/console
    sleep 60; done ) & BEAT=$!
( while true; do echo "$(date +%s) $(ps -u 1000 -o pid=,ppid=,args= | tr '\n' '|')" >> $O/ps.log; sleep 10; done ) & SAMPLER=$!

T0=$(date +%s); echo $T0 > $O/session-start.txt; say "session start"
"${AS[@]}" bash -c 'cd ~/proj && script -qc "stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 180 codex" /dev/null' \
  > $O/session.txt 2>&1
echo "session rc $?" >> $O/session.txt; date +%s > $O/session-end.txt; say "session end"
grep -q 'vendor/x86_64-unknown-linux-musl/bin/codex' $O/ps.log || fail "the Codex TUI process was never seen in the session"

first=""
daemon_up && first=$(date +%s)
for i in $(seq 30); do
  [[ -z $first ]] && daemon_up && first=$(date +%s)
  sleep 10
done
grep -m1 -n 'app-server --listen' $O/ps.log > $O/daemon-first-sample.txt
if [[ -n $first ]] || [[ -s $O/daemon-first-sample.txt ]]; then
  echo "daemon: yes (first seen $(( ${first:-$T0} - T0 )) s after the session started)" > $O/answer.txt
else
  echo "daemon: no (no app-server --listen process and no control socket in the session and the 5 minutes after)" > $O/answer.txt
fi
echo "cdw ANSWER v=$V $(cat $O/answer.txt)" > /dev/console
"${AS[@]}" bash -c 'codex features list' > $O/features.txt 2>&1
"${AS[@]}" bash -c 'codex app-server daemon stop' > $O/daemon-stop.txt 2>&1
say "done"; finish
