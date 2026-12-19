#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes and files, but it is not in the image; this
# script reads /proc, find and ss on a timer, like row 19's guest-rw-cell.sh, whose setup it repeats.
# codex-daemon, v3 (19 Dec; v2 + `ss -p`, so a connection names its process): one boot, as root in the guest. One 180 s interactive Codex 0.179.0 session without a
# login (0.179.0 then starts no daemon: its GCP and gateway setup wizards exclude it until sign-in), then the official
# `codex app-server daemon start`; the daemon must be up within 5 minutes or the run fails loudly. It is watched until
# the end time the host put on the data disk (/run/gwb/cdw-end, epoch seconds), then `codex app-server daemon stop` and
# 10 more minutes of watching. One status line a minute goes to the serial console (the host's serial.log). Readings go to /root/o and out as a tar stream on the
# disk with serial gwbout; secti.py scores them. The only way out is 10.0.2.100:443 (the host's proxy.py).
set -u
O=/root/o; mkdir -p $O/snap $O/inv
exec > $O/log.txt 2>&1
V=0.179.0
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null; [[ -n ${BEAT:-} ]] && kill "$BEAT" 2>/dev/null
  mkdir -p $O/codex-logs; cp -a $H/.codex/logs_2.sqlite* $H/.codex/log $O/codex-logs/ 2>/dev/null
  systemctl stop cdw-dns 2>/dev/null
  journalctl -o short-iso --no-pager > $O/journal.txt 2>&1
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "cdw FAIL: $*" > /dev/console; finish; }
END=$(tr -dc '0-9' < /run/gwb/cdw-end)
NOW=$(date +%s); say "setup version=$V end=$END now=$NOW"
# the end must leave the 10-minute watch after the stop, and the run may not exceed 15 hours
[[ -n $END ]] && (( END - NOW > 1500 && END - NOW < 15 * 3600 )) || fail "end time out of range"
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch; echo "rename rc $?" > $O/user.txt
getent passwd 1000 >> $O/user.txt
[[ -d /home/dev && $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || { say "uid 1000 is not dev in /home/dev"; finish; }
uname -r > $O/kernel.txt; pacman -Q systemd python iproute2 > $O/versions.txt 2>&1; nproc > $O/nproc.txt
ip -o addr > $O/addr.txt; ip route > $O/route.txt

# ---------- Node and Codex, offline, laid out as an online npm install (row 19)
tar -xJf /run/gwb/node-v22.24.0-linux-x64.tar.xz -C /usr/local --strip-components=1; echo "node rc $?" > $O/install.txt
export PATH=/usr/local/bin:$PATH
npm install -g --offline --no-audit --no-fund --omit=optional "/run/gwb/codex-$V.tgz" >> $O/install.txt 2>&1
echo "npm rc $?" >> $O/install.txt
W=$(npm root -g)/@openai/codex; P=$W/node_modules/@openai/codex-linux-x64
mkdir -p "$P" && tar -xzf "/run/gwb/codex-$V-linux-x64.tgz" -C "$P" --strip-components=1; echo "platform rc $?" >> $O/install.txt
"${AS[@]}" bash -c 'mkdir -p ~/proj ~/.codex'

# ---------- DNS: is slirp's resolver reachable under restrict=on (names only)? Then our own resolver answers every A
# query with 10.0.2.100 and logs the name; AAAA and the rest get an empty answer
cat > /root/q.py <<'EOF'
import random, socket, struct, sys
q = struct.pack(">HHHHHH", random.randrange(65536), 0x0100, 1, 0, 0, 0)
q += b"".join(bytes([len(p)]) + p.encode() for p in "cdw-canary.invalid".split(".")) + b"\0" + struct.pack(">HH", 1, 1)
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(3)
try: s.sendto(q, (sys.argv[1], 53)); s.recv(512); print("answered")
except OSError as e: print("no answer", type(e).__name__)
EOF
python3 -I /root/q.py 10.0.2.3 > $O/slirp-dns.txt 2>&1
cat > /root/dns.py <<'EOF'
import json, socket, struct, time
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 53))
log = open("/root/o/dns.jsonl", "a", buffering=1)
while True:
    q, a = s.recvfrom(512)
    try:
        i, p, labels = 12, 12, []
        while q[i]:
            labels.append(q[i + 1:i + 1 + q[i]].decode("ascii", "replace")); i += 1 + q[i]
        qtype = struct.unpack(">H", q[i + 1:i + 3])[0]; end = i + 5
    except (IndexError, struct.error):
        continue
    log.write(json.dumps({"t": round(time.time(), 1), "name": ".".join(labels).lower(), "type": qtype}) + "\n")
    head = q[:2] + struct.pack(">HHHHH", 0x8180, 1, 1 if qtype == 1 else 0, 0, 0)
    ans = (b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + socket.inet_aton("10.0.2.100")) if qtype == 1 else b""
    s.sendto(head + q[12:end] + ans, a)
EOF
systemctl stop systemd-resolved; echo "nameserver 127.0.0.1" > /etc/resolv.cdw && mv -f /etc/resolv.cdw /etc/resolv.conf
systemd-run --unit=cdw-dns python3 -I /root/dns.py; sleep 2
getent ahostsv4 cdw-check.example > $O/dns-check.txt 2>&1; echo "rc $?" >> $O/dns-check.txt

# ---------- the sampler: every 10 s uid 1000's processes (pid, ppid, start, CPU ticks, RSS, first arguments) and the
# sockets; every 5 min the files under the home (path, size); every hour df
cat > /root/sampler.py <<'EOF'
import json, os, subprocess, time
O = "/root/o"; out = open(f"{O}/proc.jsonl", "a", buffering=1); n = 0
while True:
    t = time.time(); procs = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            st = open(f"/proc/{d}/stat").read(); uid = int(open(f"/proc/{d}/status").read().split("Uid:")[1].split()[0])
            if uid != 1000:
                continue
            f = st[st.rindex(")") + 2:].split()
            args = open(f"/proc/{d}/cmdline", "rb").read().split(b"\0")[:12]
            procs.append({"pid": int(d), "ppid": int(f[1]), "start": int(f[19]), "cpu": int(f[11]) + int(f[12]),
                          "rss": int(open(f"/proc/{d}/statm").read().split()[1]) * 4096,
                          "args": [a.decode("utf-8", "replace")[:120] for a in args if a]})
        except (OSError, ValueError, IndexError):
            continue
    ss = subprocess.run(["ss", "-tunapH"], capture_output=True, text=True).stdout.splitlines()
    out.write(json.dumps({"t": round(t, 1), "procs": procs, "ss": ss}) + "\n")
    if n % 30 == 0:
        with open(f"{O}/inv/{int(t)}.tsv", "w") as g:
            for root, dirs, files in os.walk("/home/dev"):
                for x in files:
                    p = os.path.join(root, x)
                    try:
                        g.write(f"{os.lstat(p).st_size}\t{p}\n")
                    except OSError:
                        pass
    if n % 360 == 0:
        subprocess.run(["df", "-B1", "/"], stdout=open(f"{O}/df-{int(t)}.txt", "w"))
    n += 1
    time.sleep(max(0, 10 - (time.time() - t)))
EOF
python3 -I /root/sampler.py & SAMPLER=$!
# one line a minute to the serial console: the host reads it in serial.log while the VM runs
( while true; do d=$(pgrep -u 1000 -f managed-daemon | head -1)
    echo "cdw $(date -u +%T) daemon=$(pgrep -u 1000 -fc managed-daemon) updater=$(pgrep -u 1000 -fc pid-update-loop)" \
      "rss_kb=$( [[ -n $d ]] && ps -o rss= -p "$d" | tr -d ' ' || echo 0) dns=$(wc -l < $O/dns.jsonl 2>/dev/null || echo 0)" \
      "codex_kb=$(du -sk $H/.codex 2>/dev/null | cut -f1)" > /dev/console
    sleep 60; done ) & BEAT=$!

# ---------- snapshots A (before), B (after the session), C (before the stop), D (10 min after the stop), as in row 19
snap() { local d=$O/snap/$1; mkdir -p $d; date +%s > $d/t.txt
  ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args > $d/ps.txt
  systemd-cgls --no-pager > $d/cgls.txt 2>&1
  find /home /tmp /var/tmp /dev/shm /run/user \( -newer /root/M -o -cnewer /root/M \) -printf '%y %s %p\n' > $d/find.txt 2>/dev/null
  ls -la --time-style=+%s $H/.config/systemd/user $H/.local/share/systemd/user $H/.config/autostart /var/spool/cron \
    /var/lib/systemd/linger > $d/units.txt 2>&1
  df -B1 / > $d/df.txt; }
touch /root/M; sleep 1; snap A
T0=$(date +%s); echo $T0 > $O/session-start.txt; say "session start"
"${AS[@]}" bash -c 'cd ~/proj && script -qc "stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 180 codex" /dev/null' \
  > $O/session.txt 2>&1
echo "session rc $?" >> $O/session.txt; date +%s > $O/session-end.txt; say "session end"
sleep 60; snap B

# ---------- the trigger: 0.179.0 starts no daemon without a login, so the official command starts it; then liveness
"${AS[@]}" bash -c 'cd ~/proj && codex app-server daemon start' > $O/daemon-start.txt 2>&1; echo "rc $?" >> $O/daemon-start.txt
date +%s > $O/daemon-start-at.txt
live=""
for i in $(seq 30); do
  if pgrep -u 1000 -f managed-daemon > /dev/null && [[ -S $H/.codex/app-server-control/app-server-control.sock ]]; then live=1; break; fi
  sleep 10
done
"${AS[@]}" bash -c 'codex app-server daemon version' > $O/daemon-version.txt 2>&1; echo "rc $?" >> $O/daemon-version.txt
[[ -n $live ]] || fail "no managed-daemon process or control socket 5 min after daemon start"
echo "cdw LIVE: daemon up $(( $(date +%s) - $(cat $O/daemon-start-at.txt) )) s after daemon start" > /dev/console

# ---------- watch until the end time, then the stop and 10 more minutes
while (( $(date +%s) < END - 600 )); do sleep 30; done
snap C
date +%s > $O/stop-at.txt
"${AS[@]}" bash -c 'codex app-server daemon stop' > $O/daemon-stop.txt 2>&1; echo "rc $?" >> $O/daemon-stop.txt
sleep 600; snap D
"${AS[@]}" bash -c 'codex --version' > $O/version.txt 2>&1
"${AS[@]}" bash -c 'codex features list' > $O/features.txt 2>&1
say "done"; finish
