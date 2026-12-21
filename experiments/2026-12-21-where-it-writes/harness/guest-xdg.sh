#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes and files, but it is not in the image; this
# script reads /proc, find and ss on a timer, like codex-daemon's guest-cdw.sh, whose setup it repeats.
# where-it-writes (20 Dec 2026): does a coding CLI's documented home variable, or the XDG base directory variables,
# move everything it writes, or does something stay in ~? One boot, as root in the guest. /run/gwb/cell holds
# "<tool> <mode> <idle seconds>": tool = codex | claude | gemini | opencode | copilot, mode = xdg | var. The guest
# script of telemetry-off part b with two modes in place of default and off (PREDIKCE.md lists the variables and their
# sources): the target folders are created empty before the session, so a folder shows up in the inventory only if
# the tool wrote into it. Installs the tool from the pinned npm tarballs, runs one 180 s session without input and
# without a login, then watches <idle seconds> more; the file inventory at the end (snap/C/find.txt) is the reading.
# The run fails loudly if the tool's own process was never seen in the session. Readings go to /root/o and out as a
# tar stream on the disk with serial gwbout. With a network, the only way out is 10.0.2.100:443 (the host's
# proxy.py); the offline dry run has no network device at all.
set -u
O=/root/o; mkdir -p $O/snap $O/inv
exec > $O/log.txt 2>&1
read -r TOOL MODE IDLE < /run/gwb/cell
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
finish() { [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null; [[ -n ${BEAT:-} ]] && kill "$BEAT" 2>/dev/null
  systemctl stop tele-dns 2>/dev/null
  journalctl -o short-iso --no-pager > $O/journal.txt 2>&1
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "tele FAIL: $*" > /dev/console; finish; }
# SEEN: how the tool's own process shows in a sample, judged on its first three arguments, anchored at the first (so
# `timeout … claude` does not count; the sampler cuts each argument at 120 characters, so no end anchor): codex's
# node wrapper starts the vendored binary by its full path; claude runs as a native binary named claude; gemini is
# `node [one node option] …/bin/gemini` or its bundle (it may relaunch itself with a memory option)
case "$TOOL" in
  codex)  CMD=codex;  HOMES=".codex";               SEEN='^\S*/vendor/x86_64-unknown-linux-musl/bin/cod' ;;
  claude) CMD=claude; HOMES=".claude .claude.json"; SEEN='^(\S*/)?claude(\.exe)?( |$)' ;;
  gemini) CMD=gemini; HOMES=".gemini";              SEEN='^(\S*/)?node( -\S+)? \S*/(bin/gemini|gemini\.js)( |$)' ;;
  # part b (20 Dec): opencode runs as a native binary named opencode; copilot either natively or under node, to be
  # confirmed on a live process in the dry run (argv-fast.txt)
  opencode) CMD=opencode; HOMES=".local/share/opencode .config/opencode .cache/opencode"; SEEN='^(\S*/)?opencode(\.exe)?( |$)' ;;
  copilot)  CMD=copilot;  HOMES=".copilot";          SEEN='^(\S*/)?(copilot|node( -\S+)? \S*/(bin/copilot|npm-loader\.js))( |$)' ;;
  *) TOOL=""; ;;
esac
[[ -n $TOOL && $MODE =~ ^(xdg|var)$ && $IDLE =~ ^[0-9]+$ ]] && (( IDLE >= 60 && IDLE <= 3 * 3600 )) \
  || fail "bad cell: $(cat /run/gwb/cell)"
echo "$TOOL $MODE $IDLE" > $O/cell.txt; say "setup $TOOL $MODE idle=$IDLE"
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch; echo "rename rc $?" > $O/user.txt
[[ -d /home/dev && $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || fail "uid 1000 is not dev in /home/dev"
uname -r > $O/kernel.txt; nproc > $O/nproc.txt; ip -o link > $O/links.txt; ip route > $O/route.txt

# ---------- Node and the tool, offline, laid out as an online npm install
tar -xJf /run/gwb/node-v22.24.0-linux-x64.tar.xz -C /usr/local --strip-components=1; echo "node rc $?" > $O/install.txt
export PATH=/usr/local/bin:$PATH
G=$(npm root -g)
case "$TOOL" in
  codex)
    npm install -g --offline --no-audit --no-fund --omit=optional /run/gwb/codex-0.179.0.tgz >> $O/install.txt 2>&1
    mkdir -p $G/@openai/codex/node_modules/@openai/codex-linux-x64
    tar -xzf /run/gwb/codex-0.179.0-linux-x64.tgz -C $G/@openai/codex/node_modules/@openai/codex-linux-x64 --strip-components=1 ;;
  claude)
    # the wrapper's own postinstall (install.cjs) copies the platform binary over bin/claude.exe, as online
    npm install -g --offline --no-audit --no-fund --omit=optional --ignore-scripts /run/gwb/claude-code-2.1.353.tgz >> $O/install.txt 2>&1
    mkdir -p $G/@anthropic-ai/claude-code/node_modules/@anthropic-ai/claude-code-linux-x64
    tar -xzf /run/gwb/claude-code-linux-x64-2.1.353.tgz -C $G/@anthropic-ai/claude-code/node_modules/@anthropic-ai/claude-code-linux-x64 --strip-components=1
    (cd $G/@anthropic-ai/claude-code && node install.cjs) >> $O/install.txt 2>&1 ;;
  gemini)
    npm install -g --offline --no-audit --no-fund --omit=optional /run/gwb/gemini-cli-0.74.1.tgz >> $O/install.txt 2>&1 ;;
  opencode)
    # as claude: the wrapper's own postinstall.mjs copies the platform binary over bin/opencode.exe
    npm install -g --offline --no-audit --no-fund --omit=optional --ignore-scripts /run/gwb/opencode-ai-1.19.6.tgz >> $O/install.txt 2>&1
    mkdir -p $G/opencode-ai/node_modules/opencode-linux-x64
    tar -xzf /run/gwb/opencode-linux-x64-1.19.6.tgz -C $G/opencode-ai/node_modules/opencode-linux-x64 --strip-components=1
    (cd $G/opencode-ai && node postinstall.mjs) >> $O/install.txt 2>&1 ;;
  copilot)
    # laid out as npm lays it out: the package, its one dependency (detect-libc) and its platform package in its
    # node_modules, and the bin link; npm itself cannot resolve the dependency offline
    mkdir -p $G/@github/copilot/node_modules/detect-libc $G/@github/copilot/node_modules/@github/copilot-linux-x64
    tar -xzf /run/gwb/copilot-1.0.129.tgz -C $G/@github/copilot --strip-components=1
    tar -xzf /run/gwb/detect-libc-2.1.2.tgz -C $G/@github/copilot/node_modules/detect-libc --strip-components=1
    tar -xzf /run/gwb/copilot-linux-x64-1.0.129.tgz -C $G/@github/copilot/node_modules/@github/copilot-linux-x64 --strip-components=1
    chmod +x $G/@github/copilot/npm-loader.js
    ln -sf ../lib/node_modules/@github/copilot/npm-loader.js /usr/local/bin/copilot
    echo "layout rc $?" >> $O/install.txt ;;
esac
echo "install rc $?" >> $O/install.txt
# ---------- the variables (sources in PREDIKCE.md); targets exist, empty and owned by dev, before the marker
ENVX=""
if [[ $MODE == xdg ]]; then
  "${AS[@]}" bash -c 'mkdir -p ~/x/config ~/x/data ~/x/cache ~/x/state'
  ENVX="export XDG_CONFIG_HOME=$H/x/config XDG_DATA_HOME=$H/x/data XDG_CACHE_HOME=$H/x/cache XDG_STATE_HOME=$H/x/state;"
else
  case "$TOOL" in
    claude)  ENVX="export CLAUDE_CONFIG_DIR=$H/y/claude;" ;;
    codex)   ENVX="export CODEX_HOME=$H/y/codex;" ;;
    gemini)  ENVX="export GEMINI_CLI_HOME=$H/y/gemini;" ;;
    copilot) ENVX="export COPILOT_HOME=$H/y/copilot;" ;;
    *) fail "no documented home variable for $TOOL" ;;
  esac
  "${AS[@]}" bash -c "mkdir -p ~/y/$TOOL"
fi
"${AS[@]}" bash -c "$ENVX export PATH=/usr/local/bin:\$PATH; $CMD --version" > $O/version.txt 2>&1
grep -q -E '[0-9]+\.[0-9]+\.[0-9]+' $O/version.txt || fail "$CMD --version printed no version"
"${AS[@]}" bash -c 'mkdir -p ~/proj'

echo "env: $ENVX" > $O/switch.txt
for f in .codex/config.toml .gemini/settings.json; do [[ -f $H/$f ]] && { echo "== $f"; cat $H/$f; } >> $O/switch.txt; done

# ---------- DNS: our own resolver answers every A query with 10.0.2.100 and logs the name (codex-daemon's)
cat > /root/dns.py <<'EOF'
import json, socket, struct, time
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 53))
log = open("/root/o/dns.jsonl", "a", buffering=1)
while True:
    q, a = s.recvfrom(512)
    try:
        i, labels = 12, []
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
systemctl stop systemd-resolved; echo "nameserver 127.0.0.1" > /etc/resolv.tele && mv -f /etc/resolv.tele /etc/resolv.conf
systemd-run --unit=tele-dns python3 -I /root/dns.py; sleep 2

# ---------- the sampler (codex-daemon's): every 10 s uid 1000's processes and the sockets; every 5 min the home's files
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
    n += 1
    time.sleep(max(0, 10 - (time.time() - t)))
EOF
python3 -I /root/sampler.py & SAMPLER=$!
( while true; do
    echo "tele $(date -u +%T) $TOOL/$MODE procs=$(pgrep -u 1000 -c . || true) tool=$(python3 -I /root/seen.py "$SEEN" $(( $(date +%s) - 60 )) 2>/dev/null || echo -)" \
      "dns=$(wc -l < $O/dns.jsonl 2>/dev/null || echo 0) home_kb=$(cd $H && du -sck $HOMES 2>/dev/null | tail -1 | cut -f1)" > /dev/console
    sleep 60; done ) & BEAT=$!

snap() { local d=$O/snap/$1; mkdir -p $d; date +%s > $d/t.txt
  ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args > $d/ps.txt
  find /home /tmp /var/tmp /dev/shm /run/user \( -newer /root/M -o -cnewer /root/M \) -printf '%y %s %p\n' > $d/find.txt 2>/dev/null
  ls -la --time-style=+%s $H/.config/systemd/user $H/.local/share/systemd/user $H/.config/autostart /var/spool/cron \
    /var/lib/systemd/linger > $d/units.txt 2>&1
  (cd $H && du -sb $HOMES) > $d/du.txt 2>&1; }
find /home /tmp /var/tmp /dev/shm /run/user -printf '%y %s %p\n' > $O/pre.txt 2>/dev/null   # what existed before
touch /root/M; sleep 1; snap A

# ---------- one 180 s interactive session without a login, then the idle watch
# dry runs only (idle under 300 s): the tool's own help on configuration, and its command lines read every 0.2 s in
# the first 10 s of the session, to check SEEN on a live process
if (( IDLE < 300 )); then
  [[ $TOOL == copilot ]] && for t in environment logging monitoring config; do
    "${AS[@]}" bash -c "export PATH=/usr/local/bin:\$PATH; copilot help $t" > $O/help-$t.txt 2>&1; done
  ( for i in $(seq 50); do
      for d in /proc/[0-9]*; do [[ $(stat -c %u $d 2>/dev/null) == 1000 ]] || continue
        echo "$(basename $d) exe=$(readlink $d/exe 2>/dev/null) cmd=$(tr '\0' ' ' < $d/cmdline 2>/dev/null)"; done
      sleep 0.2; done | sort -u > $O/argv-fast.txt ) &
fi
T0=$(date +%s); echo $T0 > $O/session-start.txt; say "session start"
"${AS[@]}" bash -c "$ENVX export PATH=/usr/local/bin:\$PATH; cd ~/proj && script -qc 'stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 180 $CMD' /dev/null" \
  > $O/session.txt 2>&1
echo "session rc $?" >> $O/session.txt; date +%s > $O/session-end.txt; say "session end"
cat > /root/seen.py <<'EOF'
import json, re, sys
pat, t0, n = re.compile(sys.argv[1]), float(sys.argv[2]), 0
for line in open("/root/o/proc.jsonl"):
    s = json.loads(line)
    if s["t"] >= t0 and any(pat.search(" ".join(p["args"][:3])) for p in s["procs"]):
        n += 1
print(n)
EOF
python3 -I /root/seen.py "$SEEN" "$T0" > $O/tool-samples.txt
(( $(cat $O/tool-samples.txt) >= 3 )) || fail "the $TOOL process ($SEEN) was in fewer than 3 samples of the session"
echo "tele LIVE: $TOOL in $(cat $O/tool-samples.txt) samples of the session" > /dev/console
sleep 60; snap B
sleep $(( IDLE > 60 ? IDLE - 60 : 0 )); snap C
"${AS[@]}" bash -c "$ENVX export PATH=/usr/local/bin:\$PATH; $CMD --version" >> $O/version.txt 2>&1
say "done"; finish
