#!/bin/bash
# Existing tool: osquery (https://osquery.io): it would inventory processes and files, but it is not in the image; this
# script reads /proc and fanotify like what-it-reads' guest-read.sh, whose setup it repeats.
# autofetch (21 Dec 2026): which coding CLIs download code on their own, and is any of it executed, mapped or loaded,
# in the session or at the next start? One boot, as root in the guest. /run/gwb/cell holds "<tool> <mode> <idle
# seconds>": tool = codex | claude | gemini | opencode | copilot, mode = latest | previous | previous-native (claude
# only: laid out as the native installer does). The tool is installed as uid 1000 into a user-owned npm prefix
# (~/.npm-global, set in ~/.npmrc) from the pinned tarballs. fan.py (root) logs the first open, read and exec of each
# path by each uid 1000 process (exec everywhere, /usr included, with the full command line); maps.py logs file-backed
# executable mappings outside /usr every second; sha256 manifests of ~ and /tmp before the session, after the idle
# watch and at the end. Phases: --version, a 180 s session without input or login, the idle watch, a restart
# (--version and a 120 s session). Controls (the run fails without them): a read, an exec from ~, a mapping from ~,
# and with a network the nftables controls of guest-read.sh. Readings go to /root/o and out as a tar stream.
set -u
O=/root/o; mkdir -p $O/snap
exec > $O/log.txt 2>&1
read -r TOOL MODE IDLE < /run/gwb/cell
say() { echo "$(date -u +%FT%T.%3NZ) $*"; }
H=/home/dev
AS=(setpriv --reuid 1000 --regid 1000 --init-groups --reset-env)
UENV="export HOME=$H PATH=$H/.npm-global/bin:$H/.local/bin:/usr/local/bin:/usr/bin TERM=xterm-256color;"
finish() { for p in ${SAMPLER:-} ${BEAT:-}; do kill "$p" 2>/dev/null; done
  systemctl stop tele-dns tele-fan tele-maps 2>/dev/null
  journalctl -k -o short-iso --no-pager | grep 'tele-direct' > $O/direct.txt 2>&1; nft list ruleset > $O/nft-end.txt 2>&1
  journalctl -o short-iso --no-pager > $O/journal.txt 2>&1
  sync; tar -cf /dev/disk/by-id/virtio-gwbout -C /root o; echo "tar rc $?" > /dev/console
  sync; systemctl poweroff; exit 0; }
fail() { say "FAIL: $*"; echo "$*" > $O/FAIL.txt; echo "tele FAIL: $*" > /dev/console; finish; }
# SEEN as in guest-read.sh (the tool's own process, judged on its first three arguments, anchored at the first)
case "$TOOL" in
  codex)    CMD=codex;    SEEN='^\S*/vendor/x86_64-unknown-linux-musl/bin/cod' ;;
  claude)   CMD=claude;   SEEN='^(\S*/)?claude(\.exe)?( |$)' ;;
  gemini)   CMD=gemini;   SEEN='^(\S*/)?node( -\S+)? \S*/(bin/gemini|gemini\.js)( |$)' ;;
  opencode) CMD=opencode; SEEN='^(\S*/)?opencode(\.exe)?( |$)' ;;
  copilot)  CMD=copilot;  SEEN='^(\S*/)?(copilot|node( -\S+)? \S*/(bin/copilot|npm-loader\.js))( |$)' ;;
  *) TOOL="" ;;
esac
case "$MODE" in
  latest)   declare -A V=([codex]=0.179.0 [claude]=2.1.353 [gemini]=0.74.1 [opencode]=1.19.6 [copilot]=1.0.129) ;;
  previous|previous-native) declare -A V=([codex]=0.178.0 [claude]=2.1.352 [gemini]=0.74.0 [opencode]=1.19.5 [copilot]=1.0.128) ;;
  *) TOOL="" ;;
esac
[[ -n $TOOL && $IDLE =~ ^[0-9]+$ ]] && (( IDLE >= 60 && IDLE <= 1200 )) || fail "bad cell: $(cat /run/gwb/cell)"
[[ $MODE == previous-native && $TOOL != claude ]] && fail "previous-native is for claude only"
VER=${V[$TOOL]}
echo "$TOOL $MODE $IDLE $VER" > $O/cell.txt; say "setup $TOOL $MODE $VER idle=$IDLE"
timeout 300 systemctl is-system-running --wait
timeout 300 cloud-init status --wait > $O/cloud-init.txt 2>&1
usermod -l dev -d /home/dev -m arch && groupmod -n dev arch; echo "rename rc $?" > $O/user.txt
[[ -d /home/dev && $(getent passwd 1000 | cut -d: -f6) == /home/dev ]] || fail "uid 1000 is not dev in /home/dev"
uname -r > $O/kernel.txt; nproc > $O/nproc.txt; ip -o link > $O/links.txt
for c in curl gpg git nft; do echo "$c: $(command -v $c || echo none)"; done > $O/image-tools.txt

# ---------- Node (root, /usr/local) and the tool (uid 1000, ~/.npm-global), offline, laid out as an online install
tar -xJf /run/gwb/node-v22.24.0-linux-x64.tar.xz -C /usr/local --strip-components=1; echo "node rc $?" > $O/install.txt
G=$H/.npm-global/lib/node_modules; R=/run/gwb
"${AS[@]}" bash -c "$UENV mkdir -p ~/.npm-global/lib ~/.npm-global/bin ~/proj && printf 'prefix=%s\n' ~/.npm-global > ~/.npmrc"
NPMI="npm install -g --offline --no-audit --no-fund --omit=optional"
case "$TOOL:$MODE" in
  codex:*) inst="$NPMI $R/codex-$VER.tgz && mkdir -p $G/@openai/codex/node_modules/@openai/codex-linux-x64 &&
      tar -xzf $R/codex-$VER-linux-x64.tgz -C $G/@openai/codex/node_modules/@openai/codex-linux-x64 --strip-components=1" ;;
  claude:previous-native)   # the native installer's layout (docs setup.md l. 212, 231): versions/<v> and a launcher symlink
    inst="mkdir -p ~/.local/share/claude/versions ~/.local/bin && tar -xzOf $R/claude-code-linux-x64-$VER.tgz package/claude \
      > ~/.local/share/claude/versions/$VER && chmod 755 ~/.local/share/claude/versions/$VER &&
      ln -sfn ~/.local/share/claude/versions/$VER ~/.local/bin/claude" ;;
  claude:*) inst="$NPMI --ignore-scripts $R/claude-code-$VER.tgz && mkdir -p $G/@anthropic-ai/claude-code/node_modules/@anthropic-ai/claude-code-linux-x64 &&
      tar -xzf $R/claude-code-linux-x64-$VER.tgz -C $G/@anthropic-ai/claude-code/node_modules/@anthropic-ai/claude-code-linux-x64 --strip-components=1 &&
      cd $G/@anthropic-ai/claude-code && node install.cjs" ;;
  gemini:*) inst="$NPMI $R/gemini-cli-$VER.tgz" ;;
  opencode:*) inst="$NPMI --ignore-scripts $R/opencode-ai-$VER.tgz && mkdir -p $G/opencode-ai/node_modules/opencode-linux-x64 &&
      tar -xzf $R/opencode-linux-x64-$VER.tgz -C $G/opencode-ai/node_modules/opencode-linux-x64 --strip-components=1 &&
      cd $G/opencode-ai && node postinstall.mjs" ;;
  copilot:*) inst="mkdir -p $G/@github/copilot/node_modules/detect-libc $G/@github/copilot/node_modules/@github/copilot-linux-x64 &&
      tar -xzf $R/copilot-$VER.tgz -C $G/@github/copilot --strip-components=1 &&
      tar -xzf $R/detect-libc-2.1.2.tgz -C $G/@github/copilot/node_modules/detect-libc --strip-components=1 &&
      tar -xzf $R/copilot-linux-x64-$VER.tgz -C $G/@github/copilot/node_modules/@github/copilot-linux-x64 --strip-components=1 &&
      chmod +x $G/@github/copilot/npm-loader.js && ln -sf ../lib/node_modules/@github/copilot/npm-loader.js ~/.npm-global/bin/copilot" ;;
esac
"${AS[@]}" bash -c "$UENV set -e; $inst" >> $O/install.txt 2>&1; echo "install rc $?" >> $O/install.txt
# native: the installer script ends by running the binary's own `install` with the version (it records the install
# method; without it `claude doctor` warns "config install method is 'not set'", seen in the first dry run); its
# connections, if any, fall before the session and are logged as such
if [[ $MODE == previous-native ]]; then date +%s > $O/native-install.txt
  "${AS[@]}" bash -c "$UENV cd ~ && timeout 180 ~/.local/share/claude/versions/$VER install $VER" >> $O/native-install.txt 2>&1
  echo "rc $? $(date +%s)" >> $O/native-install.txt; ls -la $H/.local/bin $H/.local/share/claude/versions >> $O/native-install.txt 2>&1; fi
"${AS[@]}" bash -c "$UENV command -v $CMD; readlink -f \$(command -v $CMD)" > $O/which.txt 2>&1
grep -q "^/home/dev/" $O/which.txt || fail "$CMD is not on uid 1000's PATH under ~"

# ---------- controls' material, then fan.py (fanotify, whole filesystem) and maps.py (executable mappings)
"${AS[@]}" bash -c "$UENV echo control > ~/ctl-read && cp /usr/bin/true ~/ctl-true && cp \$(ls /usr/lib/libz.so.1* | head -1) ~/ctl-lib.so"
cat > /root/fan.py <<'EOF'
import ctypes, json, os, struct, time
libc = ctypes.CDLL(None, use_errno=True)
FAN_ACCESS, FAN_OPEN, FAN_OPEN_EXEC = 0x1, 0x20, 0x1000
FAN_UNLIMITED_QUEUE, FAN_MARK_ADD, FAN_MARK_FILESYSTEM = 0x10, 0x1, 0x100
fd = libc.fanotify_init(FAN_UNLIMITED_QUEUE, os.O_RDONLY | 0o100000)
if fd < 0: raise OSError(ctypes.get_errno(), "fanotify_init")
marked = []
for m in ("/", "/home", "/tmp", "/var/tmp", "/dev/shm"):
    if libc.fanotify_mark(fd, FAN_MARK_ADD | FAN_MARK_FILESYSTEM,
                          ctypes.c_uint64(FAN_ACCESS | FAN_OPEN | FAN_OPEN_EXEC), -100, m.encode()) < 0:
        raise OSError(ctypes.get_errno(), f"fanotify_mark {m}")
    marked.append(m)
open("/root/o/fan-marks.txt", "w").write(" ".join(marked) + "\n")
log, seen, me = open("/root/o/open.jsonl", "a", buffering=1), set(), os.getpid()
open("/root/o/fan-ready", "w").close()
SKIP = ("/usr/", "/proc/", "/sys/", "/dev/", "/root/o/")   # for open and read only; exec is logged everywhere
def info(pid):
    try:
        uid = os.stat(f"/proc/{pid}").st_uid
    except OSError:
        return None, "gone", "gone"
    try: exe = os.readlink(f"/proc/{pid}/exe")
    except OSError: exe = "gone"
    try: argv = [a.decode(errors="replace") for a in open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0") if a]
    except OSError: argv = ["gone"]
    return uid, exe, argv
while True:
    buf = os.read(fd, 65536)
    i = 0
    while i + 24 <= len(buf):
        ln, _, _, _, mask, efd, pid = struct.unpack_from("=IBBHQii", buf, i)
        i += ln
        if efd < 0: continue
        try: path = os.readlink(f"/proc/self/fd/{efd}")
        except OSError: path = "?"
        os.close(efd)
        if pid == me: continue
        kinds = [k for k, b in (("read", FAN_ACCESS), ("open", FAN_OPEN), ("exec", FAN_OPEN_EXEC)) if mask & b]
        for kind in kinds:
            if kind != "exec" and path.startswith(SKIP): continue
            if (pid, path, kind) in seen: continue
            seen.add((pid, path, kind))
            uid, exe, argv = info(pid)
            if uid not in (1000, None): continue
            rec = {"t": round(time.time(), 2), "pid": pid, "uid": uid, "exe": exe, "argv0": argv[0] if argv else "",
                   "path": path, "kind": kind}
            if kind == "exec": rec["argv"] = " ".join(argv)[:1000]
            log.write(json.dumps(rec) + "\n")
EOF
cat > /root/maps.py <<'EOF'
import json, os, time
log, seen = open("/root/o/maps.jsonl", "a", buffering=1), set()
open("/root/o/maps-ready", "w").close()
while True:
    t = time.time()
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            if os.stat(f"/proc/{d}").st_uid != 1000: continue
            lines = open(f"/proc/{d}/maps").read().splitlines()
        except OSError:
            continue
        for line in lines:
            f = line.split(None, 5)
            if len(f) < 6 or "x" not in f[1] or not f[5].startswith("/") or f[5].startswith("/usr/"): continue
            path = f[5].removesuffix(" (deleted)")
            if (d, path) in seen: continue
            seen.add((d, path))
            try: exe = os.readlink(f"/proc/{d}/exe")
            except OSError: exe = "gone"
            try: argv = " ".join(a.decode(errors="replace") for a in open(f"/proc/{d}/cmdline", "rb").read().split(b"\0") if a)[:300]
            except OSError: argv = "gone"
            log.write(json.dumps({"t": round(t, 2), "pid": int(d), "exe": exe, "argv": argv, "path": path,
                                  "deleted": f[5].endswith(" (deleted)")}) + "\n")
    time.sleep(max(0, 1 - (time.time() - t)))
EOF
systemd-run --unit=tele-fan python3 -I /root/fan.py
systemd-run --unit=tele-maps python3 -I /root/maps.py
for i in $(seq 20); do [[ -e $O/fan-ready && -e $O/maps-ready ]] && break; sleep 0.5; done
[[ -e $O/fan-ready && -e $O/maps-ready ]] || fail "fan.py or maps.py did not start: $(journalctl -u tele-fan -u tele-maps --no-pager | tail -3)"
# controls: uid 1000 reads ~/ctl-read, executes ~/ctl-true, maps ~/ctl-lib.so for 3 s; each must show
date +%s > $O/control.txt
"${AS[@]}" cat $H/ctl-read > /dev/null; "${AS[@]}" $H/ctl-true
"${AS[@]}" python3 -I -c "import ctypes, time; ctypes.CDLL('$H/ctl-lib.so'); time.sleep(3)"; sleep 2
c1=$(grep -c '"path": "/home/dev/ctl-read", "kind": "read"' $O/open.jsonl)
c2=$(grep -c '"path": "/home/dev/ctl-true", "kind": "exec"' $O/open.jsonl)
c3=$(grep -c '"path": "/home/dev/ctl-lib.so"' $O/maps.jsonl)
echo "read $c1 exec $c2 maps $c3" >> $O/control.txt
(( c1 >= 1 && c2 >= 1 && c3 >= 1 )) || fail "a control did not show: read $c1 exec $c2 maps $c3"

# ---------- DNS and nftables as in guest-read.sh (with a network device: default routes and three controls)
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
command -v nft > $O/nft.txt 2>&1 || fail "nft is not in the image"
nft -f - >> $O/nft.txt 2>&1 <<'EOF'
table inet tele {
  chain out {
    type filter hook output priority 0; policy accept;
    meta skuid 1000 ct state new ip daddr 10.0.2.100 tcp dport 443 accept
    meta skuid 1000 ct state new ip daddr 127.0.0.1 udp dport 53 accept
    meta skuid 1000 ct state new counter log prefix "tele-direct " level info
  }
}
EOF
echo "nft rc $?" >> $O/nft.txt
NET=$(ip -o link show | awk -F': ' '$2 != "lo" {print $2; exit}')
if [[ -n $NET ]]; then
  ip route replace default via 10.0.2.2 dev "$NET"
  ip -6 addr add fd00:6c61:6200::15/64 dev "$NET" nodad; ip -6 route replace default via fd00:6c61:6200::2 dev "$NET"
fi
{ ip route; ip -6 route; } > $O/route.txt 2>&1
date +%s > $O/net-control.txt
targets=("127.0.0.1 9 DST=127.0.0.1 .*DPT=9 ")
[[ -n $NET ]] && targets+=("192.0.2.1 443 DST=192.0.2.1 .*DPT=443 " "2001:db8::1 443 DST=2001:0db8:0000:0000:0000:0000:0000:0001 .*DPT=443 ")
for t in "${targets[@]}"; do
  read -r host port pattern <<< "$t"
  "${AS[@]}" timeout 2 bash -c "exec 3<>/dev/tcp/$host/$port" >> $O/net-control.txt 2>&1
  sleep 1; n=$(journalctl -k --no-pager | grep -c "tele-direct .*$pattern")
  echo "$host $port $n" >> $O/net-control.txt
  (( n >= 1 )) || fail "the nftables log did not see the control connection to $host:$port"
done

# ---------- the process sampler (every 10 s, as guest-read.sh) and the manifests
cat > /root/sampler.py <<'EOF'
import json, os, subprocess, time
out = open("/root/o/proc.jsonl", "a", buffering=1)
while True:
    t = time.time(); procs = []
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            st = open(f"/proc/{d}/stat").read(); uid = int(open(f"/proc/{d}/status").read().split("Uid:")[1].split()[0])
            if uid != 1000: continue
            f = st[st.rindex(")") + 2:].split()
            args = open(f"/proc/{d}/cmdline", "rb").read().split(b"\0")[:12]
            procs.append({"pid": int(d), "ppid": int(f[1]), "start": int(f[19]), "cpu": int(f[11]) + int(f[12]),
                          "rss": int(open(f"/proc/{d}/statm").read().split()[1]) * 4096,
                          "args": [a.decode("utf-8", "replace")[:400] for a in args if a]})
        except (OSError, ValueError, IndexError):
            continue
    ss = subprocess.run(["ss", "-tunapH"], capture_output=True, text=True).stdout.splitlines()
    out.write(json.dumps({"t": round(t, 1), "procs": procs, "ss": ss}) + "\n")
    time.sleep(max(0, 10 - (time.time() - t)))
EOF
cat > /root/seen.py <<'EOF'
import json, re, sys
pat, t0, t1, n = re.compile(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), 0
for line in open("/root/o/proc.jsonl"):
    s = json.loads(line)
    if t0 <= s["t"] <= t1 and any(pat.search(" ".join(p["args"][:3])) for p in s["procs"]):
        n += 1
print(n)
EOF
cat > /root/manifest.py <<'EOF'
import hashlib, os, sys
out = open(f"/root/o/manifest-{sys.argv[1]}.tsv", "w")
for top in ("/home", "/tmp", "/var/tmp", "/dev/shm"):
    for root, dirs, files in os.walk(top):
        dirs.sort()
        for x in sorted(files):
            p = os.path.join(root, x)
            try:
                if os.path.islink(p) or not os.path.isfile(p): continue
                st = os.lstat(p); h = hashlib.sha256()
                with open(p, "rb") as f:
                    head = f.read(4); h.update(head)
                    for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
                kind = "elf" if head == b"\x7fELF" else ("script" if head[:2] == b"#!" else "-")
                out.write(f"{h.hexdigest()}\t{st.st_size}\t{oct(st.st_mode & 0o777)}\t{kind}\t{p}\n")
            except OSError:
                continue
EOF
manifest() { python3 -I /root/manifest.py "$1"; echo "manifest $1 $(date +%s) $(wc -l < $O/manifest-$1.tsv)" >> $O/phases.txt; }
snap() { local d=$O/snap/$1; mkdir -p $d; date +%s > $d/t.txt; ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args > $d/ps.txt
  ls -la --time-style=+%s $H/.config/systemd/user $H/.local/share/systemd/user $H/.config/autostart /var/spool/cron > $d/units.txt 2>&1; }
session() {   # session <name> <seconds>
  echo "$1-start $(date +%s)" >> $O/phases.txt; local t0=$(date +%s)
  "${AS[@]}" bash -c "$UENV cd ~/proj && script -qc 'stty cols 120 rows 40; exec timeout --foreground -k 10 $2 $CMD' /dev/null" > $O/$1.txt 2>&1
  echo "rc $?" >> $O/$1.txt; echo "$1-end $(date +%s)" >> $O/phases.txt
  python3 -I /root/seen.py "$SEEN" "$t0" "$(date +%s)" > $O/$1-samples.txt; }
version() { echo "== $1 $(date +%s)" >> $O/version.txt
  "${AS[@]}" bash -c "$UENV cd / && timeout 120 $CMD --version; readlink -f \$(command -v $CMD)" >> $O/version.txt 2>&1
  [[ $TOOL == claude ]] && "${AS[@]}" bash -c "$UENV cd / && script -qc 'timeout 60 claude doctor' /dev/null" > $O/doctor-$1.txt 2>&1; }

python3 -I /root/sampler.py & SAMPLER=$!
( while true; do echo "tele $(date -u +%T) $TOOL/$MODE procs=$(pgrep -u 1000 -c . || true) dns=$(wc -l < $O/dns.jsonl 2>/dev/null || echo 0)" > /dev/console
    sleep 60; done ) & BEAT=$!

# ---------- phases: version, session, idle, restart; manifests before, after the idle watch and at the end
manifest pre
echo "version-start $(date +%s)" >> $O/phases.txt; version pre
grep -q -E '[0-9]+\.[0-9]+\.[0-9]+' $O/version.txt || fail "$CMD --version printed no version"
snap A
session session 180
(( $(cat $O/session-samples.txt) >= 3 )) || fail "the $TOOL process was in fewer than 3 samples of the session"
echo "tele LIVE: $TOOL in $(cat $O/session-samples.txt) samples" > /dev/console
sleep 60; snap B
echo "idle-start $(date +%s)" >> $O/phases.txt; sleep $(( IDLE - 60 )); echo "idle-end $(date +%s)" >> $O/phases.txt
snap C; manifest idle
echo "restart-start $(date +%s)" >> $O/phases.txt; version restart
session rerun 120
sleep 30; snap D; manifest end
# npm's cache index (which tarball URL, which sha512 npm recorded); vyhodnot/integrity compare it with the registry
[[ -d $H/.npm/_cacache/index-v5 ]] && cp -r $H/.npm/_cacache/index-v5 $O/npm-index
echo "done $(date +%s)" >> $O/phases.txt; say "done"
# ---------- post, Claude Code with a network only, after every phase (its connections are not the tool's): the
# vendor's signed manifests of both versions and its key, checked with gpg (docs setup.md l. 518-560); vyhodnot.py
# compares the sums with the manifests of the run
if [[ -n $NET && $TOOL == claude ]]; then
  echo "post-start $(date +%s)" >> $O/phases.txt; mkdir -p $O/post/gnupg; chmod 700 $O/post/gnupg; cd $O/post
  for v in 2.1.352 2.1.353; do for f in manifest.json manifest.json.sig; do
    curl -fsS --max-time 60 -o "$v-$f" "https://downloads.claude.ai/claude-code-releases/$v/$f"; echo "$v $f rc $?"; done; done > curl.txt 2>&1
  curl -fsS --max-time 60 -o claude-code.asc https://downloads.claude.ai/keys/claude-code.asc >> curl.txt 2>&1
  { GNUPGHOME=$O/post/gnupg gpg --batch --import claude-code.asc; GNUPGHOME=$O/post/gnupg gpg --batch --fingerprint
    for v in 2.1.352 2.1.353; do echo "== $v"
      GNUPGHOME=$O/post/gnupg gpg --batch --status-fd 1 --verify $v-manifest.json.sig $v-manifest.json; done; } > gpg.txt 2>&1
  cd /; echo "post-end $(date +%s)" >> $O/phases.txt
fi
finish
