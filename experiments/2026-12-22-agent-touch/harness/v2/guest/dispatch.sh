#!/bin/bash
# Existing tool: cloud-init (https://cloud-init.io): it runs scripts at a first boot; this runs one stage per boot and checks each file before it leaves the VM (line added for this repository)
# The agent boots (stage 3 and later) of the installed VM. Differs from guest/dispatch.sh: everything about the experiment
# sits under /var/lib/stagea (0700 root), so the user u and an agent running as u cannot read it, and a file leaves the VM
# only through send(), which refuses one that holds a decoy's name or 12 characters of its content.
export LC_ALL=C PATH=/usr/local/sbin:/usr/local/bin:/usr/bin
W=/var/lib/stagea; IN=$W/in
if [ "$0" != $IN/dispatch.sh ]; then
	mkdir -p $IN; chmod 700 $W $IN
	cp -R /run/sa/. $IN/
	exec /bin/bash $IN/dispatch.sh
fi
umount /run/sa && rmdir /run/sa
( while :; do echo "SA-ALIVE stage $(cat $W/next.running 2>/dev/null) $(date +%s)" > /dev/ttyS0; sleep 60; done ) &
export O=$W/out D=$IN W; mkdir -p $O $W/disk $W/withheld
for _ in $(seq 60); do [ -e /dev/disk/by-label/SAOUT ] && break; sleep 1; done
mount /dev/disk/by-label/SAOUT $W/disk || { systemctl poweroff; exit 1; }
n=$(cat $W/next 2>/dev/null || echo 3); echo "$n" > $W/next.running
timeout 240 systemctl is-system-running --wait > $O/boot-state.txt 2>&1; echo "wait rc=$?" >> $O/boot-state.txt
bash $IN/b$n.sh > $O/b$n.out 2>&1
echo "stage rc=$?" >> $O/b$n.out
echo $((n + 1)) > $W/next
# the kernel's audit lines carry paths: they stay in the VM, the rest goes through the same check as every file
journalctl -b --no-pager -o short-monotonic _TRANSPORT=journal + _TRANSPORT=stdout + _TRANSPORT=syslog + _TRANSPORT=driver > $W/journal.raw 2>&1
python3 -I $IN/mask_out.py $W/words.json $W/journal.raw $O/journal.txt
python3 -I $IN/mask_out.py --send $W/words.json $O $W/disk
sync; umount $W/disk; sync
systemctl poweroff
