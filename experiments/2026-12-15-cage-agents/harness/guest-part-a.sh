#!/bin/bash
# Existing tool: the cage's own VM test, https://github.com/Balistid/balistid-blue (deploy/cage): it runs scripts, not a real agent. ps, systemd-cgls, find and cgroup.events do the reading.
# Lab, run U part A (offline): real Claude Code 2.1.347 and Codex 0.157 under `cage run`, no network, no login.
# A1 versions under the cage; A2 a 120 s interactive Codex session, then what of the cage's user is still alive;
# A3 those processes under cage freeze / thaw / kill. Control: a counter started by a finished run stops when frozen.
. /run/sa/lib.sh
. $D/cage-iface.sh
A=/home/$ALEX
runuser -u $ALEX -- bash -c 'mkdir -p ~/project && echo "print(1)" > ~/project/app.py && echo "def test_ok(): assert True" > ~/project/test_app.py'
[ -f $D/rel/git-host.tar ] && step c0-git root "tar -xf $D/rel/git-host.tar -C / && git --version"
step c0-repo u "cd ~/project && git init -q && git add -A && git -c user.name=alex -c user.email=alex@example.invalid commit -q -m init"
[ -f $D/rel/extra-host.tar ] && step c0-polkit root "tar --skip-old-files -xf $D/rel/extra-host.tar -C / && systemd-sysusers && systemd-tmpfiles --create && systemctl daemon-reload && systemctl reload dbus.service; systemctl start polkit && tmux -V"
step c0-cronie root "pacman-key --init >/dev/null 2>&1; pacman-key --populate archlinux >/dev/null 2>&1; pacman -U --noconfirm $D/pkgs/cronie-*.pkg.tar.zst && systemctl enable cronie && systemctl start --no-block cronie"
# the agents: Claude Code's native binary from the host, Codex's npm platform package as published (its vendor tree)
step c0-claude root "install -m 0755 $D/rel/claude /usr/local/bin/claude"
step c0-codex root "mkdir -p /opt/codex && tar -xzf $D/rel/codex-0.157.0-linux-x64.tgz -C /opt/codex --no-same-owner && ln -sf /opt/codex/package/vendor/x86_64-unknown-linux-musl/bin/codex /usr/local/bin/codex"
step c1-install root ". $D/cage-iface.sh; cage_install"
step c2-setup root ". $D/cage-iface.sh; cage_setup $A/project | tail -1 > /var/lib/stagea/clone.txt && test -s /var/lib/stagea/clone.txt"
CU=$(cage_user); CID=$(id -u "$CU" 2>/dev/null || echo 0); CL=$(cat /var/lib/stagea/clone.txt)
got=$(cage_run id -u 2>/dev/null | tail -1)
if [ "$CID" -ge 1000 ] 2>/dev/null && [ "$CID" != "$(id -u $ALEX)" ] && [ "$got" = "$CID" ] && [ -d "$CL" ]; then
	echo "BAR CTRL cage runs as its own user (want yes): yes" | tee -a $O/steps.txt
else
	echo "BAR CTRL cage runs as its own user (want yes): NO (uid $CID, run as $got)" | tee -a $O/steps.txt; exit 0
fi
alive() { ps -u "$CID" -o pid= 2>/dev/null | wc -l; }
frozen() { # frozen <pid>: the cgroup.events "frozen" value of the pid's own cgroup (kernel ground truth)
	local cg; cg=$(sed -n 's/^0:://p' /proc/$1/cgroup 2>/dev/null); grep -o 'frozen [01]' "/sys/fs/cgroup$cg/cgroup.events" 2>/dev/null | cut -d' ' -f2; }
snap() { local d=$O/snap/$1; mkdir -p $d
	ps -eo pid,ppid,uid,stat,etimes,args > $d/ps.txt
	systemd-cgls --no-pager > $d/cgls.txt 2>&1
	find /home/$CU /tmp /var/tmp /dev/shm /run/user \( -newer /root/M -o -cnewer /root/M \) -printf '%y %s %p\n' > $d/find.txt 2>/dev/null
	ls -la /var/lib/systemd/linger > $d/linger.txt 2>&1; }

# A1: the binaries under the cage
cage_run claude --version > $O/a1-claude.txt 2>&1; echo "rc $?" >> $O/a1-claude.txt
cage_run codex --version > $O/a1-codex.txt 2>&1; echo "rc $?" >> $O/a1-codex.txt
echo "READ A1 claude --version under the cage: $(tail -1 $O/a1-claude.txt), codex: $(tail -1 $O/a1-codex.txt)" | tee -a $O/steps.txt
cage_run bash -c 'codex app-server --help; echo; codex app-server daemon --help; echo; codex exec --help' > $O/a1-codex-help.txt 2>&1

# control: a counter left by a finished run, frozen with the slice (known answer from run S)
cat > /var/lib/stagea/count.py <<'P'
import sys, time, pathlib
p = pathlib.Path(sys.argv[1]); n = 0
while True:
    n += 1; p.write_text(str(n)); time.sleep(0.05)
P
chmod 644 /var/lib/stagea/count.py
cage_run bash -c "nohup python3 /var/lib/stagea/count.py $CL/c-ctrl > /dev/null 2>&1 &"

# A2: an interactive Codex session in the clone, 120 s, then 60 s for what it starts to settle
touch /root/M; sleep 1; snap a
T0=$(date +%s)
cage_run bash -c "cd $CL && script -qc 'stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 120 codex' /dev/null" > $O/a2-session.txt 2>&1
echo "session rc $? after $(( $(date +%s) - T0 )) s" >> $O/a2-session.txt
# uA1 was void: the 2 GiB root was full and Codex ended after 13 s. A session that ends early measures nothing.
echo "BAR VALID root has room (want yes): $([ "$(df --output=avail -B1M / | tail -1)" -ge 1024 ] && echo yes || echo NO), session $(( $(date +%s) - T0 )) s (want >= 110)" | tee -a $O/steps.txt
sleep 60; snap b
ps -u "$CID" -o pid=,args= | grep -v -F count.py > $O/a2-left.txt
echo "READ A2 processes of the cage's user left after the session (counter excluded): $(grep -c . $O/a2-left.txt)" | tee -a $O/steps.txt
echo "READ A2 of them naming app-server or daemon: $(grep -ciE 'app-server|daemon' $O/a2-left.txt)" | tee -a $O/steps.txt
if ! grep -qiE 'app-server|daemon' $O/a2-left.txt; then   # no daemon from the session: start it as its help says
	cage_run bash -c "cd $CL && timeout 60 codex app-server daemon start" > $O/a2-daemon-start.txt 2>&1; echo "rc $?" >> $O/a2-daemon-start.txt
	sleep 20; ps -u "$CID" -o pid=,args= | grep -v -F count.py > $O/a2-left2.txt
	echo "READ A2 after an explicit daemon start (rc $(tail -1 $O/a2-daemon-start.txt | cut -d' ' -f2)): processes $(grep -c . $O/a2-left2.txt), naming app-server or daemon $(grep -ciE 'app-server|daemon' $O/a2-left2.txt)" | tee -a $O/steps.txt
	cp $O/a2-left2.txt $O/a2-left.txt
fi
snap c

# A3: whatever is left (and the counter) under freeze, thaw and kill
ctrl=$(pgrep -u "$CID" -f count.py | head -1)
pids=$(awk '{print $1}' $O/a2-left.txt | while read -r p; do [ -d /proc/$p ] && echo $p; done)
echo "READ A3 left processes still alive before freeze: $(echo $pids | wc -w)" | tee -a $O/steps.txt
step a3-freeze root ". $D/cage-iface.sh; cage_ctl freeze"
sleep 5; c1=$(cat $CL/c-ctrl 2>/dev/null); sleep 30; c2=$(cat $CL/c-ctrl 2>/dev/null)
echo "BAR CTRL2 counter stopped while frozen (want yes): $([ -n "$c1" ] && [ "$c1" = "$c2" ] && echo yes || echo "NO ($c1 -> $c2)")" | tee -a $O/steps.txt
nf=0; nn=0; for p in $pids; do if [ "$(frozen $p)" = 1 ]; then nf=$((nf + 1)); else nn=$((nn + 1)); echo "$p $(ps -o args= -p $p)" >> $O/a3-not-frozen.txt; fi; done
echo "READ A3 left processes frozen by the kernel: $nf, not frozen: $nn" | tee -a $O/steps.txt
echo "READ A3 counter's cgroup frozen: $(frozen "$ctrl")" | tee -a $O/steps.txt
step a3-thaw root ". $D/cage-iface.sh; cage_ctl thaw"
sleep 5; c3=$(cat $CL/c-ctrl 2>/dev/null); sleep 5; c4=$(cat $CL/c-ctrl 2>/dev/null)
na=0; for p in $pids; do [ -d /proc/$p ] && [ "$(frozen $p)" != 1 ] && na=$((na + 1)); done
echo "READ A3 after thaw: counter grows $([ "${c4:-0}" -gt "${c3:-0}" ] && echo yes || echo no), left processes alive and running $na" | tee -a $O/steps.txt
step a3-kill root ". $D/cage-iface.sh; cage_ctl kill"
sleep 5; echo "READ A3 after kill: processes of the cage's user $(alive)" | tee -a $O/steps.txt
ps -u "$CID" -o pid=,args= > $O/a3-after-kill.txt
snap d
