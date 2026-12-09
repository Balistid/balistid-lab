#!/usr/bin/bash
# Existing tool: audit-testsuite (https://github.com/linux-audit/audit-testsuite): the kernel's audit regression suite, but it needs gcc and Perl modules image v4 lacks, and it has no case for Balistid Blue's path= and dir= rules on a write or chmod that Landlock or a read-only mount refuses.
# PID 1 of one run of predictions/blue-rules-refused-v2.md on a copy of image v4 (v1 wrote with python3, which the
# image lacks): per case a path= and a dir= rule in Balistid Blue's form, each on its own directory with one existing
# file, one write (cp onto it: O_WRONLY|O_TRUNC) and one chmod of each file; the exit statuses, the audit log, the
# rules, the kernel and the LSM list go as a tar stream to /dev/vdb.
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
mkdir -p /run/audit /run/b14 && chmod 0700 /run/audit
( auditd -n -c /etc/audit; echo "auditd exited rc=$?" ) > /run/audit/auditd.out 2>&1 &
for _ in {1..20}; do [[ -e /run/audit/audit.log ]] && break; sleep 0.5; done
auditctl -e 1 -b 8192 -r 0 > /dev/null || echo "B14| STOP auditctl -e failed"
G=/tmp/b14
CASES=(control dac landlock erofs)
umask 022
for c in "${CASES[@]}"; do
  for form in path dir; do mkdir -p "$G/$c/$form" && echo x > "$G/$c/$form/f"; done
  echo y > "$G/$c/src"   # cp's source, outside both rule directories and readable in every case
done
mount --bind "$G/erofs" "$G/erofs" && mount -o remount,bind,ro "$G/erofs" || echo "B14| STOP the read-only bind failed"
# Blue's rule text (balistid-blue internal/install/decoy.go); the failure rule goes last, since an event carries only
# the key of the rule added earlier (run gap2)
for c in "${CASES[@]}"; do
  auditctl -a always,exit -F path="$G/$c/path/f" -F perm=wa -k b14path || echo "B14| STOP the path rule on $c failed"
  auditctl -a always,exit -F dir="$G/$c/dir" -F perm=wa -k b14dir || echo "B14| STOP the dir rule on $c failed"
done
auditctl -a always,exit -F arch=b64 -S openat,fchmodat,fchmodat2 -F success=0 -k b14fail \
  || echo "B14| STOP the failure rule failed"
try() {   # case, form, attempt, command...: the exit status into rcs.txt
  local c=$1 form=$2 attempt=$3; shift 3
  "$@" > /dev/null 2>&1
  echo "$c $form $attempt $?" >> /run/b14/rcs.txt
}
as_case() {   # case, command...: the command as the case's refusing layer runs it
  local c=$1; shift
  case $c in
    dac) setpriv --reuid=1000 --regid=1000 --clear-groups "$@" ;;
    landlock) landrun --rox /usr --ro /etc --ro "$G/landlock" -- "$@" ;;
    *) "$@" ;;
  esac
}
for c in "${CASES[@]}"; do
  for form in path dir; do
    try "$c" "$form" write as_case "$c" /usr/bin/cp "$G/$c/src" "$G/$c/$form/f"
    try "$c" "$form" chmod as_case "$c" /usr/bin/chmod 0666 "$G/$c/$form/f"
  done
done
sleep 1
auditctl -l > /run/b14/rules.txt
uname -r > /run/b14/kernel.txt
cat /sys/kernel/security/lsm > /run/b14/lsm.txt 2>&1
auditctl -D > /dev/null
sleep 1
cp /run/audit/audit.log /run/b14/audit.log
echo "B14| rcs: $(tr '\n' ';' < /run/b14/rcs.txt)"
if tar -cf /dev/vdb -C /run b14 && sync; then echo "B14| END"; else echo "B14| STOP the export to /dev/vdb failed"; fi
sleep 2
echo o > /proc/sysrq-trigger
sleep 20
