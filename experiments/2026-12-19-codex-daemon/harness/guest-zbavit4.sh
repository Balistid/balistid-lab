#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes, but it is not in the image; this script reads ps and the file system on a timer, like guest-hranice.sh.
# Part 4 of "how do you get rid of the daemon?" (19 Dec): one offline boot with Codex 0.179.0, as root in the guest.
# The steps of PREDIKCE4.md: start the daemon by hand, run the user-level recipe one command at a time, then a new
# session and 3 minutes. One status line a minute on the serial console; answers in /root/o/steps.txt. Deletes only
# inside this VM. Fails loudly if the daemon and the updater never ran.
set -u
O=/root/o; mkdir -p $O/look
exec > $O/log.txt 2>&1
V=$(tr -dc '0-9.' < /run/gwb/cell)
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null; [[ -n ${BEAT:-} ]] && kill "$BEAT" 2>/dev/null
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "cdw FAIL: $*" > /dev/console; finish; }
step() { echo "$(date -u +%T) $*" >> $O/steps.txt; echo "cdw STEP $*" > /dev/console; }
n_daemon() { pgrep -u 1000 -fc 'app-server --liste[n]'; }
n_upd() { pgrep -u 1000 -fc 'pid-update-loo[p]'; }
state() { echo "daemon=$(n_daemon) updater=$(n_upd) package_kb=$(du -sk $H/.codex/packages/app-server-daemon 2>/dev/null | cut -f1)" \
  "dirs=$(ls -d $H/.codex/packages/app-server-daemon $H/.codex/app-server-daemon $H/.codex/app-server-control 2>/dev/null | wc -l)" \
  "codex_kb=$(du -sk $H/.codex 2>/dev/null | cut -f1)"; }
session() { "${AS[@]}" bash -c "cd ~/proj && script -qc \"stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 $1 codex\" /dev/null" \
  > $O/session-$2.txt 2>&1; }
as_dev() { echo "\$ $1" >> $O/recipe.txt; "${AS[@]}" bash -c "$1" >> $O/recipe.txt 2>&1; echo "rc $?" >> $O/recipe.txt; }

say "setup version=$V"
[[ $V == 0.179.0 ]] || fail "cell is not 0.179.0: '$V'"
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
step "1 session 180 s + daemon start"; session 180 1
"${AS[@]}" bash -c 'codex app-server daemon start' > $O/start-1.txt 2>&1
ok=""; for i in $(seq 12); do [[ $(n_daemon) -ge 1 && $(n_upd) -ge 1 ]] && { ok=1; break; }; sleep 10; done
[[ -n $ok ]] || fail "step 1: daemon=$(n_daemon) updater=$(n_upd) after daemon start and 2 minutes"
step "1 done: $(state)"
find $H/.codex -maxdepth 2 -printf '%y %s %P\n' | sort -k3 > $O/look/tree-1.txt

# 2 the recipe, one command at a time
step "2 recipe"
as_dev 'codex features disable daemon_auto_start'
as_dev 'codex app-server daemon stop'
as_dev "pkill -u \"\$USER\" -f 'pid-update-loo[p]'"
as_dev 'rm -rf ~/.codex/packages/app-server-daemon ~/.codex/app-server-daemon ~/.codex/app-server-control'
sleep 10; step "2 after the recipe: $(state)"
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-2.txt

# 3
step "3 new session 120 s"; session 120 3
for m in 1 2 3; do sleep 60; step "3 after $m min: $(state)"; done
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-3.txt
find $H/.codex -maxdepth 2 -printf '%y %s %P\n' | sort -k3 > $O/look/tree-3.txt
du -sk $H/.codex/* 2>/dev/null | sed "s#$H/##" | sort -n > $O/look/du-3.txt
cp $H/.codex/config.toml $O/look/config.toml 2>/dev/null
step "done: $(state)"
say "done"; finish
