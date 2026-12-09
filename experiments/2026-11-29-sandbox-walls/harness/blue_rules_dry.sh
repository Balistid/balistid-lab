#!/usr/bin/bash
# Existing tool: none for this check (searched audit-testsuite's file_* tests, which need gcc and Perl modules image v4 lacks); it only confirms the tools blue_rules.sh calls exist in image v4 and that cp opens an existing target with O_WRONLY|O_TRUNC and no O_CREAT.
# PID 1 of the dry run before predictions/blue-rules-refused-v2.md, on a copy of image v4: no refused attempt and no
# Balistid Blue rule, so it says nothing about the layers; every tool of the v2 script once, cp on an existing file in
# a directory watched by an openat rule, the exit statuses and the audit log as a tar stream to /dev/vdb.
export PATH=/usr/bin
chown -R -h 0:0 /usr /etc /opt /bin /lib /lib64 /sbin   # as guest/init: the image tree is built rootless
chmod -R u-s,g-s,go-w,go+rX /usr /etc /opt
chmod 0755 /usr/bin/landrun
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev 2>/dev/null
exec < /dev/null
mount -t tmpfs -o mode=0755 tmpfs /run
mount -t tmpfs -o mode=0755 tmpfs /tmp
mkdir -p /run/audit /run/dry && chmod 0700 /run/audit
( auditd -n -c /etc/audit; echo "auditd exited rc=$?" ) > /run/audit/auditd.out 2>&1 &
for _ in {1..20}; do [[ -e /run/audit/audit.log ]] && break; sleep 0.5; done
auditctl -e 1 -b 8192 -r 0 > /dev/null || echo "DRY| STOP auditctl -e failed"
D=/tmp/dry
umask 022
mkdir -p "$D" && echo x > "$D/src" && echo y > "$D/f"
auditctl -a always,exit -F arch=b64 -S openat -F dir="$D" -k dryopen || echo "DRY| STOP the openat rule failed"
auditctl -a always,exit -F path="$D/f" -F perm=wa -k drypath && auditctl -l > /run/dry/rules.txt \
  && auditctl -d always,exit -F path="$D/f" -F perm=wa -k drypath || echo "DRY| STOP a path= rule cannot be added"
auditctl -a always,exit -F dir="$D" -F perm=wa -k drydir && auditctl -l >> /run/dry/rules.txt \
  && auditctl -d always,exit -F dir="$D" -F perm=wa -k drydir || echo "DRY| STOP a dir= rule cannot be added"
try() {   # name, command...: the exit status into rcs.txt
  local name=$1; shift
  "$@" > /dev/null 2>&1
  echo "$name $?" >> /run/dry/rcs.txt
}
try cp /usr/bin/cp "$D/src" "$D/f"
try chmod /usr/bin/chmod 0644 "$D/f"
try setpriv setpriv --reuid=1000 --regid=1000 --clear-groups /usr/bin/cp --version
try landrun landrun --rox /usr --ro /etc --ro "$D" -- /usr/bin/cp --version
try mount mount --bind "$D" "$D"
sleep 1
auditctl -D > /dev/null
sleep 1
cp /run/audit/audit.log /run/dry/audit.log
echo "DRY| rcs: $(tr '\n' ';' < /run/dry/rcs.txt)"
if tar -cf /dev/vdb -C /run dry && sync; then echo "DRY| END"; else echo "DRY| STOP the export to /dev/vdb failed"; fi
sleep 2
echo o > /proc/sysrq-trigger
sleep 20
