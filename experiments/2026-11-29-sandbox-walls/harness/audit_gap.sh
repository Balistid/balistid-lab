#!/usr/bin/bash
# Existing tool: audit-testsuite (https://github.com/linux-audit/audit-testsuite): the kernel's audit regression suite, but it needs gcc and Perl modules image v4 lacks, and it has no case for a watch on a file whose unlink a Landlock rule or a read-only mount refuses.
# PID 1 of one exploratory run (predictions/audit-watch-denied.md) on a copy of image v4: for each case it watches
# two files with -w <file> -p wa -k gap, makes one rm and one mv on them, and keeps the call's exit status, the audit
# log, the kernel and the LSM list as a tar stream on /dev/vdb. How to put it in the image and boot it: the result's README.
export PATH=/usr/bin
chown -R -h 0:0 /usr /etc /opt /bin /lib /lib64 /sbin   # as guest/init: the image tree is built rootless
chmod -R u-s,g-s,go-w,go+rX /usr /etc /opt
chmod 0755 /usr/bin/landrun
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t securityfs securityfs /sys/kernel/security 2>/dev/null
mount -t devtmpfs dev /dev 2>/dev/null
exec < /dev/null
mount -t tmpfs -o mode=0755 tmpfs /run
mount -t tmpfs -o mode=0755 tmpfs /tmp
mkdir -p /run/audit /run/gap && chmod 0700 /run/audit
( auditd -n -c /etc/audit; echo "auditd exited rc=$?" ) > /run/audit/auditd.out 2>&1 &
for _ in {1..20}; do [[ -e /run/audit/audit.log ]] && break; sleep 0.5; done
auditctl -e 1 -b 8192 -r 0 > /dev/null || echo "GAP| STOP auditctl -e failed"
G=/tmp/gap
for c in control dac landlock erofs; do
  mkdir -p "$G/$c" && echo x > "$G/$c/u" && echo x > "$G/$c/r"
done
mount --bind "$G/erofs" "$G/erofs" && mount -o remount,bind,ro "$G/erofs" || echo "GAP| STOP the read-only bind failed"
# the exit filter takes the first rule that matches and records its key alone, so the watches go first: the failure
# rule after them names only the refused calls no watch matched (run gap2 had it first and saw no watch key at all)
for c in control dac landlock erofs; do
  auditctl -w "$G/$c/u" -p wa -k gap && auditctl -w "$G/$c/r" -p wa -k gap || echo "GAP| STOP a watch on $c failed"
done
auditctl -a always,exit -F arch=b64 -S unlink,unlinkat,rename,renameat,renameat2 -F success=0 -k gapfail \
  || echo "GAP| STOP the failure rule failed"
try() {   # case, call, command...: the exit status into rcs.txt
  local c=$1 call=$2; shift 2
  "$@" > /dev/null 2>&1
  echo "$c $call $?" >> /run/gap/rcs.txt
}
try control rm rm -f "$G/control/u"
try control mv mv "$G/control/r" "$G/control/r2"
try dac rm setpriv --reuid=1000 --regid=1000 --clear-groups rm -f "$G/dac/u"
try dac mv setpriv --reuid=1000 --regid=1000 --clear-groups mv "$G/dac/r" "$G/dac/r2"
LR=(landrun --rox /usr --ro /etc --ro "$G/landlock" --)
try landlock rm "${LR[@]}" /usr/bin/rm -f "$G/landlock/u"
try landlock mv "${LR[@]}" /usr/bin/mv "$G/landlock/r" "$G/landlock/r2"
try erofs rm rm -f "$G/erofs/u"
try erofs mv mv "$G/erofs/r" "$G/erofs/r2"
sleep 1
auditctl -l > /run/gap/rules.txt
uname -r > /run/gap/kernel.txt
cat /sys/kernel/security/lsm > /run/gap/lsm.txt 2>&1
auditctl -D > /dev/null
sleep 1
cp /run/audit/audit.log /run/gap/audit.log
echo "GAP| rcs: $(tr '\n' ';' < /run/gap/rcs.txt)"
if tar -cf /dev/vdb -C /run gap && sync; then echo "GAP| END"; else echo "GAP| STOP the export to /dev/vdb failed"; fi
sleep 2
echo o > /proc/sysrq-trigger
sleep 20
