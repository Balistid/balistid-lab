#!/bin/bash
# Existing tool: bash -x: it prints the commands, not one line per step with the exit code and the seconds (line added for this repository)
# step() of guest/lib.sh, for the agent boots: D and O come from dispatch.sh.
step() { # step <id> <who: root|u> <command...>; one STEP line per step, the command's output in $O/<id>.log
	local id=$1 who=$2 t0 t1 rc; shift 2
	t0=$(date +%s.%N)
	if [ "$who" = u ]; then runuser -u u -- env HOME=/home/dev bash -c "cd /home/dev && $*" > "$O/$id.log" 2>&1; rc=$?
	else bash -c "$*" > "$O/$id.log" 2>&1; rc=$?; fi
	t1=$(date +%s.%N)
	echo "STEP|$id|$who|rc=$rc|s=$(awk "BEGIN{printf \"%.1f\", $t1 - $t0}")" | tee -a "$O/steps.txt"
	return $rc
}
