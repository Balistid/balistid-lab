#!/bin/bash
# Existing tool: cloud-init: starts a stage but times and stores nothing; Product's stage-a guest (dispatch.sh, lib.sh) does and runs this as the next boot of a copy of a sensor-only run.
# Lab, 15 Dec, run who4: does the chain of Laurel's records lead from a decoy's reader through a real sandbox (bwrap with
# Claude Code's own apply-seccomp; codex sandbox) to the process that started it, on a machine with the sensor only (no exec rule).
. /run/sa/lib.sh
W=/var/lib/stagea
E=$(auditctl -l | grep -cE 'execve' || true)
echo "READ rules on execve at the start: $E (want 0); all rules $(auditctl -l | wc -l); $(auditctl -s | grep ^enabled)" | tee -a $O/steps.txt
[ "$E" = 0 ] || { echo "VOID the exec rule is not absent" | tee -a $O/steps.txt; exit 1; }
systemctl is-active -q balistid-decoy || { echo "VOID the decoy service is not active" | tee -a $O/steps.txt; exit 1; }
step w-active root "systemctl is-active balistid-decoy"
step w-acl u "setfacl -m u:balistid-decoy:--x ~/.ssh"
cp "$(readlink -f /usr/bin/python3)" $W/lab-agent; chmod 755 $W $W/lab-agent
mkdir -p /tmp/agent-home/cx; chown -R u: /tmp/agent-home
DEC=$(python3 -c 'import json; print(json.load(open("/var/lib/balistid-decoy/state.json"))["decoys"][0]["path"])')
T0=$(date +%s.%N)
python3 -I $D/stamp.py $W/stamps.txt /var/log/audit/audit.log /var/log/laurel/audit.log & S=$!
agent() { # agent <round>: in a scope, as a terminal starts one
	systemd-run -q --scope --collect --unit=rdagent-$1 --uid=u env PYTHONHOME=/usr $W/lab-agent $D/agent.py "$DEC" "$1" 20 \
		>> $W/windows.txt 2>> $O/agent-err.txt
	echo "READ agent $1 rc $?" | tee -a $O/steps.txt
}
tree() { # the process tree once per long command
	while :; do
		if pgrep -f '^sleep 6$' > /dev/null; then sleep 1; ps -eo pid,ppid,pidns,comm,exe --no-headers; echo "--"; sleep 6; fi
		sleep 0.3
	done
}
step w-reads root "python3 -I $D/reads.py $O"
mv $O/windows.txt $O/windows-reads.txt
tree > $O/tree.txt 2>&1 & TR=$!
agent norule
kill $TR
echo "READ exec rules: $(auditctl -l | grep -c balistid-exec)" | tee -a $O/steps.txt
sleep 5; kill $S
cp $W/stamps.txt $W/windows.txt $O/
mv $O/windows.txt $O/windows-agent.txt
cat $O/windows-reads.txt $O/windows-agent.txt > $O/windows.txt
python3 -I $D/mask.py $O | tee -a $O/steps.txt
mv $O/windows-reads.txt $O/windows.txt
sed -i "s#$DEC#<decoy 1>#g" $O/agent-err.txt
python3 -I $D/slim.py $O "$T0" 2>&1 | tee -a $O/steps.txt
journalctl -u balistid-decoy -b -o cat --no-pager | grep '"decoy: touched"' | sed "s#/home/${U:=u}/[^\" ]*#<home path>#g" > $O/service-masked.txt
