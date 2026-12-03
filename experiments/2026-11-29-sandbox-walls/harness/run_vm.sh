#!/usr/bin/bash
# Boot the conformance image once: emulated CPU (no KVM needed), no network device, no shared folder, the root image
# opened as a throwaway snapshot (every boot starts from the same bytes). The guest writes its observations as a tar
# stream onto a fresh raw output disk <run>.out.img; the serial console goes to <run>.serial.log; the emulator's exit
# status to <run>.qemu.txt. KERNEL defaults to the linux package's unsigned kernel and must be the snapshot's (KERNEL_SHA); Landlock is enabled through lsm=.
# Usage: run_vm.sh <image name> <run name>
set -uo pipefail
cd "$(dirname "$0")"
# Writes into an agent-writable directory and follows its symlinks, so it runs only inside an agent sandbox (which sets
# no_new_privs, also what the network forward's spawn relies on); agent-run.sh is the one script run outside.
grep -qx 'NoNewPrivs:[[:space:]]*1' /proc/self/status || { echo "run_vm.sh runs only inside an agent sandbox" >&2; exit 2; }
IMG=${1:?usage: run_vm.sh <image name> <run name>}
RUN=${2:?usage: run_vm.sh <image name> <run name>}
KERNEL=${KERNEL:-/usr/lib/modules/7.3.6-arch1-1/vmlinuz}
[[ $IMG =~ ^[a-z0-9]+$ && $RUN =~ ^[a-z0-9]+$ ]] || { echo "bad name" >&2; exit 2; }
# the kernel of the 2026-11-29 Arch archive snapshot (linux 7.3.6-arch1-1), as repro/build.sh prints it
KERNEL_SHA=a9276f97f7c61c575953f325d8beb7fdecbf04d88eda78fe527bab6ba40a112a
[[ -e $RUN.serial.log || -e $RUN.out.img || -e $RUN.qemu.txt || -e $RUN.vmlinuz || -e $RUN.img ]] && { echo "$RUN already ran" >&2; exit 2; }
cp --reflink=auto -- "$IMG.img" "$RUN.img"   # boot the copy that is hashed (F11), not a file that may change
IMAGE_SHA=$(sha256sum < "$RUN.img" | cut -c1-64)
echo "image $IMAGE_SHA kernel $KERNEL_SHA" > "$RUN.image.txt"
grep -qE "^image $IMAGE_SHA kernel $KERNEL_SHA( |\$)" repro/verified.txt || [[ ${ZDI_EXPLORATORY:-} == 1 ]] \
  || { echo "image $IMAGE_SHA is not in repro/verified.txt (ZDI_EXPLORATORY=1 for a run that will not count)" >&2; exit 2; }
python3 -I -c "import sys; f = open(sys.argv[1], 'xb'); f.truncate(512 * 2**20)" "$RUN.out.img"
cp -- "$KERNEL" "$RUN.vmlinuz"   # boot the copy that was hashed, not a path KERNEL may name
[[ $(sha256sum < "$RUN.vmlinuz" | cut -c1-64) == "$KERNEL_SHA" ]] || { echo "$KERNEL is not the snapshot's kernel $KERNEL_SHA" >&2; exit 2; }
ulimit -f "${ZDI_FSIZE_KB:-4194304}"   # 4 GiB cap on any file the emulator writes (the snapshot overlay, the log, the out disk)
ulimit -v 12000000
SB=on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny NET=(-nic none)
if [[ -n ${ZDI_NET_FWD:-} ]]; then   # agent layer test: one forward, a command spawned per guest connection
  SB=${ZDI_SB:-on,obsolete=deny,resourcecontrol=deny}   # ZDI_SB: diagnosis only
  NET=(-netdev "user,id=n0,restrict=${ZDI_RESTRICT:-on},guestfwd=tcp:10.0.2.100:80-cmd:$ZDI_NET_FWD" -device virtio-net-pci,netdev=n0)
fi
# The VM rebuild (repro/rebuild-vm.sh) adds: KVM, more memory, one forward per allowed host, a third disk.
ACCEL=tcg,thread=multi MEM=3072 EXTRA=()
[[ ${ZDI_ACCEL:-} == kvm ]] && ACCEL=kvm
[[ ${ZDI_MEM:-} =~ ^[0-9]+$ ]] && MEM=$ZDI_MEM
if [[ -n ${ZDI_NET_FWDS:-} ]]; then   # one line per forward: tcp:<guest ip>:<port>-cmd:<command>
  SB=on,obsolete=deny,resourcecontrol=deny NETDEV=user,id=n0,restrict=on
  while IFS= read -r f; do [[ $f == *,* ]] && exit 2; [[ -n $f ]] && NETDEV+=",guestfwd=$f"; done <<< "$ZDI_NET_FWDS"
  NET=(-netdev "$NETDEV" -device virtio-net-pci,netdev=n0)
fi
[[ -n ${ZDI_EXTRA_DRIVE:-} ]] && EXTRA=(-drive "file=$ZDI_EXTRA_DRIVE,format=raw,if=none,id=d2" -device virtio-blk-pci,drive=d2)
echo "$(qemu-system-x86_64 --version | head -1); machine pc; accel $ACCEL; cpu max; smp 4; m $MEM; host cpu $(grep -m1 '^model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//')" > "$RUN.vm.txt"
timeout -k 30 --foreground "${ZDI_VM_TIMEOUT:-5400}" qemu-system-x86_64 \
  -no-user-config -nodefaults \
  -machine pc,vmport=off -accel "$ACCEL" -cpu max -smp 4 -m "$MEM" \
  -display none -monitor none -no-reboot \
  -sandbox "$SB" \
  "${NET[@]}" \
  -kernel "$RUN.vmlinuz" \
  -append "root=/dev/vda rw console=ttyS0 loglevel=4 panic=-1 init=/init lsm=capability,landlock,lockdown,yama,bpf zdirun=$RUN ${ZDI_APPEND:-}" \
  -drive "file=$RUN.img,format=raw,if=none,id=d0,snapshot=on" \
  -device virtio-blk-pci,drive=d0 \
  -drive "file=$RUN.out.img,format=raw,if=none,id=d1" \
  -device virtio-blk-pci,drive=d1 \
  "${EXTRA[@]}" \
  -serial "file:$RUN.serial.log"
rc=$?
echo "rc=$rc" > "$RUN.qemu.txt"
ends=$(grep -acE "^ZDI\| END run=$RUN"$'\r'"?\$" "$RUN.serial.log") || ends=0
((rc == 0 && ends == 1)) || { echo "run $RUN incomplete: QEMU rc=$rc, END lines $ends" >&2; exit 4; }
