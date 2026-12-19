#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes, but it is not in the image; this script reads ps and the file system on a timer, like guest-hranice.sh.
# "How do you get rid of the daemon?" (19 Dec): one offline boot with Codex 0.173.0, as root in the guest. The steps of
# PREDIKCE.md with one status line a minute on the serial console; answers in /root/o/steps.txt. Fails loudly if the
# daemon and the updater never ran in step 1.
set -u
O=/root/o; mkdir -p $O/look
exec > $O/log.txt 2>&1
V=0.173.0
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
state() { echo "daemon=$(n_daemon) updater=$(n_upd) package_kb=$(du -sk $H/.codex/packages/app-server-daemon 2>/dev/null | cut -f1)"; }
session() { "${AS[@]}" bash -c "cd ~/proj && script -qc \"stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 $1 codex\" /dev/null" \
  > $O/session-$2.txt 2>&1; }

say "setup version=$V"
[[ $(tr -dc '0-9.' < /run/gwb/cell) == "$V" ]] || fail "cell is not $V"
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
loginctl show-user dev -p Linger > $O/linger.txt 2>&1

( while true; do echo "cdw $(date -u +%T) $(state)" > /dev/console; sleep 60; done ) & BEAT=$!
( while true; do echo "$(date +%s) $(ps -u 1000 -o pid=,ppid=,args= | tr '\n' '|')" >> $O/ps.log; sleep 10; done ) & SAMPLER=$!

# 1
step "1 session 180 s"; session 180 1
ok=""; for i in $(seq 12); do [[ $(n_daemon) -ge 1 && $(n_upd) -ge 1 ]] && { ok=1; break; }; sleep 10; done
[[ -n $ok ]] || fail "step 1: daemon=$(n_daemon) updater=$(n_upd) after the session and 2 minutes"
step "1 done: $(state)"
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-1.txt

# 2
step "2 features disable daemon_auto_start + daemon stop"
"${AS[@]}" bash -c 'codex features disable daemon_auto_start' > $O/disable-auto.txt 2>&1; echo "rc $?" >> $O/disable-auto.txt
"${AS[@]}" bash -c 'codex app-server daemon stop' > $O/stop-2.txt 2>&1; echo "rc $?" >> $O/stop-2.txt
sleep 300
step "2 after 5 min: $(state)"
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-2.txt

# 3
step "3 second session 120 s"; session 120 3; sleep 60
step "3 after the session and 1 min: $(state)"
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-3.txt

# 4
step "4 features disable daemon_updates"
"${AS[@]}" bash -c 'codex features disable daemon_updates' > $O/disable-updates.txt 2>&1; echo "rc $?" >> $O/disable-updates.txt
for m in 2 4 6; do sleep 120; step "4 after $m min: $(state)"; done
ps -u 1000 -o pid,ppid,sid,args > $O/look/ps-4.txt

# 5 what could bring it back, and what stays
"${AS[@]}" bash -c 'systemctl --user list-unit-files --no-pager; systemctl --user list-units --all --no-pager' > $O/look/systemd-user.txt 2>&1
ls -la $H/.config/systemd/user $H/.local/share/systemd/user /etc/systemd/user $H/.config/autostart > $O/look/unit-dirs.txt 2>&1
crontab -u dev -l > $O/look/crontab.txt 2>&1; ls -la /var/spool/cron >> $O/look/crontab.txt 2>&1
find $H/.codex -maxdepth 4 \( -name '*.pid' -o -name '*.sock' -o -name 'settings.json' -o -name '*.lock' \) -printf '%y %s %P\n' > $O/look/pid-sock-settings.txt 2>&1
for f in $(find $H/.codex -maxdepth 4 -name settings.json); do echo "== ${f#$H/}"; cat "$f"; echo; done > $O/look/settings-json.txt 2>&1
cp $H/.codex/config.toml $O/look/config.toml 2>/dev/null
du -sk $H/.codex/* $H/.codex/packages/* 2>/dev/null | sed "s#$H/##" > $O/look/du.txt
"${AS[@]}" bash -c 'codex features list' > $O/look/features.txt 2>&1
step "5 done: $(state)"
say "done"; finish
