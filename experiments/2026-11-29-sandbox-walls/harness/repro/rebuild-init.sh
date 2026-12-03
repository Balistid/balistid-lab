#!/usr/bin/bash
# PID 1 of the rebuild guest (repro/rebuild-vm.sh, ENGINEERING.md V1 and rule 5): the root is the pinned Arch
# container's layer, the third disk holds the source tree (src/) and room for the build (work/). The guest reaches
# only the hosts in /zdi/hosts: each name resolves to its own 10.0.2.x address, which QEMU forwards to that host's
# port 443 (TLS runs from the guest to the host); with restrict=on nothing else leaves. zdimode=spike checks the
# route; zdimode=build runs repro/build.sh unchanged, as the CI container does, with /out mounted, so build.sh
# leaves the image there for the host to hash. The last line is the END marker.
export PATH=/usr/bin LANG=C.UTF-8
mount -t proc proc /proc && mount -t sysfs sys /sys && mount -t devtmpfs dev /dev
mkdir -p /dev/pts /dev/shm && mount -t devpts devpts /dev/pts && mount -t tmpfs tmpfs /dev/shm
mount -t tmpfs tmpfs /run
arg() { tr ' ' '\n' < /proc/cmdline | sed -n "s/^$1=//p"; }
RUN=$(arg zdirun) MODE=$(arg zdimode)
finish() { echo "ZDI| END run=$RUN"; sync; sleep 2; echo o > /proc/sysrq-trigger; sleep 60; }
stop() { echo "ZDI| STOP $*"; echo o > /proc/sysrq-trigger; sleep 60; }

for m in failover net_failover virtio_net; do insmod "/zdi/modules/$m.ko" || stop "insmod $m"; done
ip link set lo up && ip link set eth0 up && ip addr add 10.0.2.15/24 dev eth0 || stop "eth0 did not come up"
{ echo "127.0.0.1 localhost"; cat /zdi/hosts; } > /etc/hosts
mkdir -p /mnt/x /src /work /out   # /tmp on the disk too: the build's temporary files outgrow a RAM tmpfs
mount /dev/vdc /mnt/x && mount --bind /mnt/x/src /src && mount -o remount,bind,ro /src \
  && mount --bind /mnt/x/work /work && mount --bind /mnt/x/out /out && mount --bind /mnt/x/tmp /tmp \
  && chmod 1777 /tmp || stop "the source disk did not mount"
echo "ZDI| rebuild mode=$MODE kernel $(uname -r) hosts $(wc -l < /zdi/hosts)"

case $MODE in
  spike)
    echo "ZDI| spike pacman $(pacman -V | sed -n 's/.*\(Pacman v[0-9.]*\).*/\1/p')"
    while read -r _ host; do
      code=$(curl -sS -m 30 -o /dev/null -w '%{http_code}' "https://$host/" 2>&1); rc=$?
      echo "ZDI| spike $host rc=$rc http=$code"
    done < /zdi/hosts
    curl -sS -m 15 -o /dev/null https://example.com/ 2>/dev/null; echo "ZDI| spike outside example.com rc=$?"
    ;;
  build)
    bash /src/experiments/2026-11-29-sandbox-walls/harness/repro/build.sh; echo "ZDI| build rc=$?"
    ;;
  *) stop "zdimode must be spike or build" ;;
esac
finish
