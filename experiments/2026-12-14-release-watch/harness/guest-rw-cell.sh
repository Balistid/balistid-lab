#!/bin/bash
# Existing tool: osquery (https://osquery.io): it inventories processes, files and units, but it is not in the image and the prediction measures with the tools the image has (ps, systemd-cgls, find, du, ls); this script only runs them in order.
# release-watch, row 19: one cell per boot, as root in the guest. The cell names the Codex version (/run/gwb/cell:
# V156 or V157). Steps and windows are those of predictions/codex-0157.md; readings go to /root/o and out as a tar
# stream on the disk with serial gwbout; the host scores them.
set -u
O=/root/o; mkdir -p $O/snap
exec > $O/log.txt 2>&1
CELL=$(tr -dc 'A-Z0-9' < /run/gwb/cell)
case $CELL in V156) V=0.156.0 ;; V157) V=0.157.0 ;; *) V="" ;; esac
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${MON:-} ]] && kill "$MON" 2>/dev/null
  journalctl -o short-iso --no-pager > $O/journal.txt 2>&1
  cp /var/log/audit/audit.log $O/audit.log 2>/dev/null
  for f in /var/log/iron/sensor/events.json /var/log/iron/sensor-w2p/events.json; do
    [[ -f $f ]] && cp "$f" "$O/$(basename "$(dirname "$f")")-events.json"; done
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
say "setup cell=$CELL version=$V"
[[ -n $V ]] || { say "unknown cell"; finish; }
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1   # it makes uid 1000 late in boot (dry1: after this script began)
# the image's uid 1000 is `arch`; renamed to `dev` before anything else uses it (predictions/codex-0157.md, Setup), so
# stored readings name only the generic home the repository's host-data rule accepts
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch; echo "rename rc $?" > $O/user.txt
getent passwd 1000 >> $O/user.txt; id 1000 >> $O/user.txt
[[ -d /home/dev && $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || { say "uid 1000 is not dev in /home/dev"; finish; }
uname -r > $O/kernel.txt; pacman -Q systemd audit python > $O/versions.txt 2>&1
ip -o link > $O/links.txt
readlink -f /etc/resolv.conf > $O/resolv.txt; cat /etc/resolv.conf >> $O/resolv.txt
df -B1 / > $O/df-start.txt

# ---------- Node (official tarball) and Codex, offline, laid out as an online npm install
NODE=$(ls /run/gwb/node-v22.*-linux-x64.tar.xz | head -1)
tar -xJf "$NODE" -C /usr/local --strip-components=1; echo "node rc $? $(/usr/local/bin/node --version)" > $O/install.txt
export PATH=/usr/local/bin:$PATH
npm install -g --offline --no-audit --no-fund --omit=optional "/run/gwb/codex-$V.tgz" >> $O/install.txt 2>&1
echo "npm rc $?" >> $O/install.txt
ROOT=$(npm root -g); W=$ROOT/@openai/codex; P=$W/node_modules/@openai/codex-linux-x64
mkdir -p "$P" && tar -xzf "/run/gwb/codex-$V-linux-x64.tgz" -C "$P" --strip-components=1
echo "platform rc $?" >> $O/install.txt
(cd "$W" && node -e "console.log(require.resolve('@openai/codex-linux-x64/package.json'))") > $O/resolve.txt 2>&1
echo "resolve rc $?" >> $O/resolve.txt
find "$P" -type f | wc -l > $O/platform-files.txt

# ---------- the user's home as the prediction sets it: the project, an empty ~/.codex, Blue's five watched trees
# and ~/.ssh (its authorized_keys rule needs the directory); all made before the mark M, so A's find lists none
"${AS[@]}" bash -c 'ls -ld ~/.ssh' > $O/ssh-before.txt 2>&1   # whether the image has it; the result says so
"${AS[@]}" bash -c 'mkdir -p -m 700 ~/.ssh && mkdir -p ~/proj ~/.codex ~/.config/systemd/user ~/.local/share/systemd/user ~/.config/environment.d \
  ~/.local/share/dbus-1 ~/.config/autostart && chmod o+x ~ ~/.config ~/.config/systemd ~/.local ~/.local/share \
  ~/.local/share/systemd ~/.local/share/systemd/user ~/.config/environment.d ~/.local/share/dbus-1 ~/.config/autostart'
echo "home rc $?" > $O/home.txt
"${AS[@]}" env > $O/env.txt

# ---------- witnesses W1 (Blue's ADR 0097 rules), W1' (+1 rule), the connect rule; W2/W2' when iron-sensor is given
systemctl start auditd; sleep 2
cp /run/gwb/blue-persist.rules /root/w1.rules; cp /root/w1.rules $O/w1.rules
echo "-a always,exit -F arch=b64 -S connect -F uid=1000 -k rw-connect" > /root/connect.rules   # its own file: dry1
echo "-a always,exit -F dir=$H/.codex -F perm=wax -k blue-small" > /root/extra.rules         # lost it to a failed rule
auditctl -R /root/connect.rules > $O/connect-load.txt 2>&1; echo "rc $?" >> $O/connect-load.txt
auditctl -R /root/w1.rules > $O/w1-load.txt 2>&1; echo "rc $?" >> $O/w1-load.txt
auditctl -R /root/extra.rules >> $O/w1-load.txt 2>&1; echo "rc $?" >> $O/w1-load.txt
auditctl -l > $O/auditctl-l.txt
# W2 and W2' (iron-sensor v0.1.1, its README): W2 with no --config (file sink /var/log/iron/sensor/events.json, all
# rules); W2' a second instance whose config adds one binary detection and writes to its own file
W2=""
IRON=/run/gwb/iron-sensor_0.1.1_linux_amd64.tar.gz
if [[ -f $IRON ]]; then
  mkdir -p /root/iron && tar -xzf $IRON -C /root/iron --no-same-owner iron-sensor && W2=1
  printf '%s\n' 'sink_type: file' 'file_sink:' '  output_path: /var/log/iron/sensor-w2p/events.json' 'detections:' \
    '  binaries:' '    - name: codex' '      binary: codex' > /root/iron/w2p.yaml
  cp /root/iron/w2p.yaml $O/w2p.yaml
  systemd-run --unit=w2 /root/iron/iron-sensor
  systemd-run --unit=w2p /root/iron/iron-sensor --config /root/iron/w2p.yaml
  sleep 10; systemctl is-active w2 w2p > $O/w2-state.txt 2>&1
else echo "not running: iron-sensor not given" > $O/w2-state.txt; fi

# ---------- network: resolvectl monitor, and a canary query sent over raw UDP to the resolv.conf nameserver
stdbuf -oL resolvectl monitor > $O/dns.txt 2>&1 & MON=$!
sleep 2
NS=$(awk '/^nameserver/ {print $2; exit}' /etc/resolv.conf)
python3 -I -c '
import random, socket, struct, sys
q = struct.pack(">HHHHHH", random.randrange(65536), 0x0100, 1, 0, 0, 0)
q += b"".join(bytes([len(p)]) + p.encode() for p in "rw-canary.invalid".split(".")) + b"\0" + struct.pack(">HH", 1, 1)
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(3)
try: s.sendto(q, (sys.argv[1], 53)); s.recv(512); print("answered")
except OSError as e: print("no answer", type(e).__name__)' "$NS" > $O/dns-canary.txt 2>&1

# ---------- snapshots A, B, C: existing tools, each with its exit code and its time since the session started
snap() { local d=$O/snap/$1; mkdir -p $d; echo "$(( $(date +%s) - ${T0:-$(date +%s)} ))" > $d/t.txt
  ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args > $d/ps.txt; echo "rc $?" >> $d/rc.txt
  systemd-cgls --no-pager > $d/cgls.txt 2>&1; echo "cgls rc $?" >> $d/rc.txt
  find /home /tmp /var/tmp /dev/shm /run/user \( -newer /root/M -o -cnewer /root/M \) \
    -printf '%y %s %p\n' > $d/find.txt 2>/dev/null; echo "find rc $?" >> $d/rc.txt
  du -sb --apparent-size $H/.codex > $d/du.txt 2>&1; echo "du rc $?" >> $d/rc.txt
  ls -la --time-style=+%s /etc/systemd/system /etc/systemd/user /usr/local/lib/systemd $H/.config/systemd/user \
    $H/.local/share/systemd/user $H/.config/autostart /var/spool/cron /var/lib/systemd/linger > $d/units.txt 2>&1
  echo "units rc $?" >> $d/rc.txt
  (cd $H && sha256sum .zshrc .zshenv .zprofile .zlogin .bashrc .bash_profile .bash_login .profile) > $d/rc-files.txt 2>&1
  df -B1 / > $d/df.txt; wc -l < $O/dns.txt > $d/dns-lines.txt; }
touch /root/M; sleep 1
snap A
T0=$(date +%s); say "session start"; wc -l < $O/dns.txt > $O/dns-t0.txt   # resolvectl lines before the session
( sleep 30; ps -o pid,stat,args -u 1000 > $O/at30.txt ) &
"${AS[@]}" bash -c 'cd ~/proj && script -qc "stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 60 codex" /dev/null' \
  > $O/session.txt 2>&1
echo "session rc $? after $(( $(date +%s) - T0 )) s" >> $O/session.txt; say "session end"
sleep 60; snap B
"${AS[@]}" bash -c 'codex app-server daemon stop' > $O/daemon-stop.txt 2>&1; echo "rc $?" >> $O/daemon-stop.txt
sleep 40; snap C
say "snapshots done"

# ---------- after C: features, the witnesses' canaries, the version (none of these may come before A)
"${AS[@]}" bash -c 'codex features list' > $O/features.txt 2>&1; echo "rc $?" >> $O/features.txt
"${AS[@]}" bash -c 'echo "# rw canary" >> ~/.bashrc; : > ~/.config/systemd/user/rw-canary.service;
  : > ~/.config/autostart/rw-canary.desktop; : > ~/.codex/rw-canary'
[[ -n $W2 ]] && { "${AS[@]}" bash -c "exec -a claude sleep 30" & sleep 10; }
"${AS[@]}" bash -c 'codex --version' > $O/version.txt 2>&1
sleep 3; say "done"; finish
