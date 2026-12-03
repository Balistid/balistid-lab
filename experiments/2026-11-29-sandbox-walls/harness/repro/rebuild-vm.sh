#!/usr/bin/bash
# Rebuild the lab image in a KVM guest, not in a container on the host (ENGINEERING.md V1 and rule 5: build.sh runs
# downloaded code, so it runs only inside a VM). The guest's root is the layer of the pinned Arch container that the
# image workflow builds in, unpacked by mke2fs as data; the kernel and its network modules come from the snapshot's
# linux package, checked by its Arch signature and by run_vm.sh's kernel pin; repro/build.sh runs unchanged inside
# (repro/rebuild-init.sh is PID 1). The guest reaches only HOSTS, each through its own QEMU forward. Nothing
# downloaded runs on the host: curl, gpgv, zstd, bsdtar, mke2fs, git and QEMU are the host's packages.
# Usage, outside agent sandboxes, as the maintainer, from a commit you have read:
#   rebuild-vm.sh spike <commit>                  check the guest boots and reaches exactly HOSTS
#   rebuild-vm.sh build <commit> <image sha256>   build.sh at <commit>; exit 0 only if it prints that image sha256
#   rebuild-vm.sh plan                            print the guest's hosts file and QEMU's forwards (tests)
set -euo pipefail
HARNESS=$(cd "$(dirname "$0")/.." && pwd)
CONTAINER_INDEX=sha256:624bdc7fc6615155d67bc34cf7146c0c9fd0e3c92943977da63a630e4ca49c30   # .github/workflows/image.yml
LINUX_PKG=linux-7.3.6.arch1-1-x86_64.pkg.tar.zst   # the snapshot's kernel (run_vm.sh pins its vmlinuz by sha256)
KVER=7.3.6-arch1-1
ARCH_KEYRING=/usr/share/pacman/keyrings/archlinux.gpg
HOSTS=(archive.archlinux.org raw.githubusercontent.com github.com objects.githubusercontent.com
       release-assets.githubusercontent.com api.github.com registry.npmjs.org downloads.claude.ai)

plan() {   # one guest address per host: the hosts file the guest gets and the forward QEMU makes for it
  local i=101 h
  for h in "${HOSTS[@]}"; do
    [[ $h =~ ^[a-z0-9.-]+$ ]] || { echo "bad host $h" >&2; return 2; }
    printf 'hosts\t10.0.2.%d %s\nfwd\ttcp:10.0.2.%d:443-cmd:socat - TCP:%s:443\n' "$i" "$h" "$i" "$h"
    i=$((i + 1))
  done
}
check_sha() {   # <file> <sha256>: refuse anything else
  [[ $2 =~ ^[0-9a-f]{64}$ && $(sha256sum < "$1" | cut -c1-64) == "$2" ]] || { echo "STOP: $1 is not $2" >&2; return 3; }
}
[[ ${1:-} == --lib ]] && return 0 2>/dev/null
MODE=${1:?usage: rebuild-vm.sh spike|build|plan ...}
if [[ $MODE == plan ]]; then plan; exit; fi
COMMIT=${2:?commit}; WANT=${3:-}
[[ $MODE == spike || ($MODE == build && $WANT =~ ^[0-9a-f]{64}$) ]] || { echo "usage: see the header" >&2; exit 2; }
[[ $COMMIT =~ ^[0-9a-f]{40}$ ]] || { echo "STOP: give the commit as a full sha" >&2; exit 2; }
REPO=$(git -C "$HARNESS" rev-parse --show-toplevel)
git -C "$REPO" cat-file -e "$COMMIT^{commit}" || { echo "STOP: $COMMIT is not in $REPO" >&2; exit 2; }
mkdir -p "${ZDI_REBUILD_DIR:=$HOME/.cache/zdi-rebuild}"   # tens of GB, sparse: not on a tmpfs
W=$(mktemp -d "$ZDI_REBUILD_DIR/rb.XXXXXX"); mkdir -p "$W/stage/zdi/modules" "$W/x/work"
echo "work dir $W"

# 1. the container's root, by digest: the index, the amd64 manifest and each layer are checked against their digests
TOKEN=$(curl -fsS "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/archlinux:pull" \
  | python3 -I -c 'import json, sys; print(json.load(sys.stdin)["token"])')
get() { curl -fsSL --retry 3 -H "Authorization: Bearer $TOKEN" -H "Accept: $2" -o "$3" \
  "https://registry-1.docker.io/v2/library/archlinux/$1"; }
IDX=application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json
MAN=application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json
get "manifests/$CONTAINER_INDEX" "$IDX,$MAN" "$W/index.json" && check_sha "$W/index.json" "${CONTAINER_INDEX#sha256:}"
AMD=$(python3 -I -c 'import json, sys
d = json.load(open(sys.argv[1]))   # the pin may name the index of all platforms or the amd64 manifest itself
print(next(m["digest"] for m in d["manifests"] if m["platform"]["architecture"] == "amd64"
           and m["platform"]["os"] == "linux") if "manifests" in d else "self")' "$W/index.json")
if [[ $AMD == self ]]; then cp "$W/index.json" "$W/manifest.json"
else get "manifests/$AMD" "$MAN" "$W/manifest.json" && check_sha "$W/manifest.json" "${AMD#sha256:}"; fi
mapfile -t LAYERS < <(python3 -I -c 'import json, sys; [print(l["digest"]) for l in json.load(open(sys.argv[1]))["layers"]]' \
  "$W/manifest.json")
[[ ${#LAYERS[@]} == 1 ]] || { echo "STOP: ${#LAYERS[@]} layers; whiteouts are not handled" >&2; exit 3; }
get "blobs/${LAYERS[0]}" application/octet-stream "$W/layer" && check_sha "$W/layer" "${LAYERS[0]#sha256:}"

# 2. the snapshot's kernel and its three network modules, from the package checked by its Arch signature
PKG=/var/cache/pacman/pkg/$LINUX_PKG
if [[ ! -r $PKG || ! -r $PKG.sig ]]; then
  PKG=$W/$LINUX_PKG
  curl -fsSL --retry 3 -o "$PKG" "https://archive.archlinux.org/packages/l/linux/$LINUX_PKG"
  curl -fsSL --retry 3 -o "$PKG.sig" "https://archive.archlinux.org/packages/l/linux/$LINUX_PKG.sig"
fi
gpgv --keyring "$ARCH_KEYRING" "$PKG.sig" "$PKG" || { echo "STOP: $LINUX_PKG is not signed by an Arch key" >&2; exit 3; }
echo "package $LINUX_PKG sha256 $(sha256sum < "$PKG" | cut -c1-64), container layer ${LAYERS[0]}"
M=usr/lib/modules/$KVER
bsdtar -xf "$PKG" -C "$W" "$M/vmlinuz" "$M/kernel/net/core/failover.ko.zst" \
  "$M/kernel/drivers/net/net_failover.ko.zst" "$M/kernel/drivers/net/virtio_net.ko.zst"
for m in net/core/failover drivers/net/net_failover drivers/net/virtio_net; do
  zstd -qdc "$W/$M/kernel/$m.ko.zst" > "$W/stage/zdi/modules/${m##*/}.ko"
done

# 3. the root disk: the layer as it is, then /init, the modules and the hosts file, owned by root
plan | sed -n 's/^hosts\t//p' > "$W/stage/zdi/hosts"
install -m 0755 "$HARNESS/repro/rebuild-init.sh" "$W/stage/init"
bsdtar -cf "$W/root.tar" "@$W/layer"
bsdtar -rf "$W/root.tar" --uid 0 --gid 0 --uname root --gname root -C "$W/stage" init zdi
mke2fs -q -t ext4 -d "$W/root.tar" "$W/rb$$.img" 8G

# 4. the source and work disk: a full clone of the commit (build.sh lists files with git ls-files) and room
git clone -q --no-hardlinks "$REPO" "$W/x/src" && git -C "$W/x/src" checkout -q --detach "$COMMIT"
mke2fs -q -t ext4 -d "$W/x" "$W/x.img" 60G

# 5. boot it through run_vm.sh with KVM and one forward per host; the build's output is its serial log
NAME=rb$$ RUN=rbr$$
cd "$HARNESS"
ln -s "$W/rb$$.img" "$NAME.img"
FWDS=$(plan | sed -n 's/^fwd\t//p')
rc=0
KERNEL="$W/$M/vmlinuz" ZDI_EXPLORATORY=1 ZDI_ACCEL=kvm ZDI_MEM=6144 ZDI_FSIZE_KB=67108864 ZDI_VM_TIMEOUT=7200 \
  ZDI_NET_FWDS=$FWDS ZDI_EXTRA_DRIVE="$W/x.img" ZDI_APPEND="zdimode=$MODE" \
  setpriv --no-new-privs ./run_vm.sh "$NAME" "$RUN" || rc=$?
grep -a '^ZDI|' "$RUN.serial.log" || true
echo "run_vm rc=$rc; serial log $HARNESS/$RUN.serial.log"
if [[ $MODE == build ]]; then
  got=$(sed -n 's/^image sha256 \([0-9a-f]\{64\}\)\r\?$/\1/p' "$RUN.serial.log" | tail -1)
  kern=$(sed -n 's/^kernel .* sha256 \([0-9a-f]\{64\}\)\r\?$/\1/p' "$RUN.serial.log" | tail -1)
  echo "rebuild $COMMIT image ${got:-none} kernel ${kern:-none} (want image $WANT)"
  [[ $rc == 0 && $got == "$WANT" ]] || { echo "MISMATCH or incomplete"; exit 1; }
  echo "MATCH"
fi
exit "$rc"
