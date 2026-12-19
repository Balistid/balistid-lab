#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes, but it is not in the image; this script reads ps and the file system on a timer, like guest-hranice.sh.
# Part 2 of "how do you get rid of the daemon?" (19 Dec): one offline boot with the Codex version in /run/gwb/cell
# (0.173.0 or 0.179.0), as root in the guest. The steps of PREDIKCE2.md (0.173.0) or PREDIKCE3.md (0.179.0, where the
# daemon is started by hand because a signed-out 0.179.0 never starts it); one status line a minute on the serial
# console; answers in /root/o/steps.txt. Deletes only inside this VM. Fails loudly if step 1 never had both processes.
set -u
O=/root/o; mkdir -p $O/look
exec > $O/log.txt 2>&1
V=$(tr -dc '0-9.' < /run/gwb/cell)
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null; [[ -n ${BEAT:-} ]] && kill "$BEAT" 2>/dev/null
  mkdir -p $O/codex-logs; cp -a $H/.codex/logs_2.sqlite* $O/codex-logs/ 2>/dev/null
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "cdw FAIL: $*" > /dev/console; finish; }
step() { echo "$(date -u +%T) $*" >> $O/steps.txt; echo "cdw STEP $*" > /dev/console; }
n_daemon() { pgrep -u 1000 -fc 'app-server --listen'; }
n_upd() { pgrep -u 1000 -fc 'pid-update-loop'; }
state() { echo "daemon=$(n_daemon) updater=$(n_upd) package_kb=$(du -sk $H/.codex/packages/app-server-daemon 2>/dev/null | cut -f1)" \
  "dirs=$(ls -d $H/.codex/packages/app-server-daemon $H/.codex/app-server-daemon $H/.codex/app-server-control 2>/dev/null | wc -l)"; }
session() { "${AS[@]}" bash -c "cd ~/proj && script -qc \"stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 $1 codex\" /dev/null" \
  > $O/session-$2.txt 2>&1; }
by_hand() { [[ $V == 0.179.0 ]] && { "${AS[@]}" bash -c 'codex app-server daemon start' > $O/start-$1.txt 2>&1; echo "rc $?" >> $O/start-$1.txt; }; }

say "setup version=$V"
[[ $V =~ ^0\.17[39]\.0$ ]] || fail "unknown version '$V'"
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch
[[ $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || fail "uid 1000 is not dev in /home/dev"
tar -xJf /run/gwb/node-v22.24.0-linux-x64.tar.xz -C /usr/local --strip-components=1
export PATH=/usr/local/bin:$PATH
npm install -g --offline --no-audit --no-fund --omit=optional "/run/gwb/codex-$V.tgz" > $O/install.txt 2>&1
W=$(npm root -g)/@openai/codex; P=$W/node_modules/@openai/codex-linux-x64
mkdir -p "$P" && tar -xzf "/run/gwb/codex-$V-linux-x64.tgz" -C "$P" --strip-components=1
"${AS[@]}" bash -c 'codex --version' > $O/version.txt 2>&1
grep -q "$V" $O/version.txt || fail "codex --version does not say $V"
"${AS[@]}" bash -c 'mkdir -p ~/proj'

( while true; do echo "cdw $(date -u +%T) v=$V $(state)" > /dev/console; sleep 60; done ) & BEAT=$!
( while true; do echo "$(date +%s) $(ps -u 1000 -o pid=,ppid=,args= | tr '\n' '|')" >> $O/ps.log; sleep 10; done ) & SAMPLER=$!

# 1
step "1 session 180 s"; session 180 1; by_hand 1
ok=""; for i in $(seq 12); do [[ $(n_daemon) -ge 1 && $(n_upd) -ge 1 ]] && { ok=1; break; }; sleep 10; done
[[ -n $ok ]] || fail "step 1: daemon=$(n_daemon) updater=$(n_upd) after the session and 2 minutes"
step "1 done: $(state)"

# 2 the user-level recipe
step "2 user recipe"
"${AS[@]}" bash -c 'codex features disable daemon_auto_start; codex app-server daemon stop; pkill -u dev -f "app-server daemon pid-update-loop"; echo "pkill rc $?"; sleep 2
  rm -rf ~/.codex/packages/app-server-daemon ~/.codex/app-server-daemon ~/.codex/app-server-control; echo "rm rc $?"' > $O/recipe.txt 2>&1
sleep 10; step "2 after the recipe: $(state)"
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-2.txt

# 3
step "3 second session 120 s"; session 120 3
for m in 1 2 3; do sleep 60; step "3 after $m min: $(state)"; done
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-3.txt

# 4 the admin policy
step "4 admin policy"
"${AS[@]}" bash -c 'codex features enable daemon_auto_start' > $O/enable-auto.txt 2>&1
mkdir -p /etc/codex && printf '[features]\ndaemon_updates = false\n' > /etc/codex/requirements.toml
"${AS[@]}" bash -c 'codex features list' > $O/look/features-4.txt 2>&1
step "4 third session 180 s"; T4=$(date +%s); session 180 4; by_hand 4
for m in 1 2 3 4 5 6; do sleep 60; step "4 after $m min: $(state)"; done
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-4.txt
awk -v t=$T4 '$1>=t && /pid-update-loop/' $O/ps.log | wc -l > $O/look/updater-samples-step4.txt
awk -v t=$T4 '$1>=t && /app-server --listen/' $O/ps.log | wc -l > $O/look/daemon-samples-step4.txt
cp $H/.codex/config.toml $O/look/config.toml 2>/dev/null
"${AS[@]}" bash -c 'codex app-server daemon stop' > $O/look/stop-4.txt 2>&1
step "done: $(state)"
say "done"; finish
