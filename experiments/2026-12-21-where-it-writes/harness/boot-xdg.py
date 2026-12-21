# Existing tool: virt-install --cloud-init (virt-manager): needs libvirt, which neither this host nor the CI runner has; plain QEMU with a NoCloud seed is what it would start.
"""Boot the Arch cloud image once (fresh overlay, QEMU TCG, NIC with restrict=on) and run one guest script as root.

  python3 -I boot.py <run name> <guest script> [file to put on the data disk ...]
The guest script and the files go on a vfat data disk labelled GWBDATA (mounted read-only at /run/gwb); the script
starts from cloud-init's bootcmd as the transient unit gwb-probe and must write a tar stream to the disk with serial
gwbout (/dev/disk/by-id/virtio-gwbout), then power off. Nothing downloaded is executed on the host."""
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

G = Path(os.environ["GWB_DIR"])  # holds img/ (the downloads) and runs/
IMG = G / "img" / "Arch-Linux-x86_64-cloudimg.qcow2"
IMG_SHA = "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361"
run, script, extra = sys.argv[1], Path(sys.argv[2]), [Path(p) for p in sys.argv[3:]]
R = G / "runs" / run
R.mkdir(parents=True)
def sha(p):
    with open(p, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()
assert sha(IMG) == IMG_SHA, "image sha256 differs"

seed = R / "seed"
seed.mkdir()
(seed / "user-data").write_text("""#cloud-config
bootcmd:
  - [mkdir, -p, /run/gwb]
  - [mount, -o, ro, /dev/disk/by-label/GWBDATA, /run/gwb]
  - [systemd-run, --no-block, --unit=gwb-probe, /bin/bash, /run/gwb/gwb.sh]
""")
(seed / "meta-data").write_text(f"instance-id: {run}\nlocal-hostname: gwb\n")
shutil.copy(script, seed / "gwb.sh")
subprocess.run(["genisoimage", "-quiet", "-output", str(R / "seed.iso"), "-volid", "cidata", "-joliet", "-rock",
                str(seed / "user-data"), str(seed / "meta-data")], check=True)
size_kib = 16384 + sum(p.stat().st_size for p in extra) // 1024 * 2
data = R / "data.img"
subprocess.run(["mkfs.vfat", "-n", "GWBDATA", "-C", str(data), str(size_kib)], check=True, capture_output=True)
for p in [seed / "gwb.sh", *extra]:
    subprocess.run(["mcopy", "-i", str(data), str(p), "::" + p.name], check=True)
subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", str(IMG), str(R / "root.qcow2")], check=True)
# opt-in, for rows after 17 (unset, nothing changes): GWB_GROW=<GiB> grows the overlay (cloud-init grows the partition
# and the filesystem at boot); GWB_NONET=1 boots with no network device at all
GROW = os.environ.get("GWB_GROW", "")
if GROW:
    subprocess.run(["qemu-img", "resize", "-q", str(R / "root.qcow2"), f"+{int(GROW)}G"], check=True)
NONET = os.environ.get("GWB_NONET") == "1"
# opt-in, row 22 (unset, nothing changes): GWB_FWD=<proxy.py> and GWB_DENY=<file of networks> add the only way out,
# guest TCP to 10.0.2.100:443 handed to one proxy process per connection (restrict=on stays). The whole run, the
# wait for the lock included, then ends after SECONDS (where-it-writes, 20 Dec: codex-daemon's 22:25 end is dropped,
# nothing else changes).
FWD, DENY = os.environ.get("GWB_FWD", ""), os.environ.get("GWB_DENY", "")
NET, SECONDS = "user,id=n0,restrict=on", "2400"


if FWD:
    assert not NONET and Path(DENY).is_file(), "GWB_DENY must name the deny file"
    assert not any(c in FWD + DENY + str(R) for c in ", "), "no commas or spaces in the paths"
    NET += f",guestfwd=tcp:10.0.2.100:443-cmd:/usr/bin/python3 -I {FWD} {R / 'net.jsonl'} {DENY}"
out = R / "out.img"
with open(out, "wb") as f:
    f.truncate(1 << 30)   # sparse; F1 writes more than 64 MiB of logs (runs 1 and 2 were cut there)
ACCEL = {"tcg": "tcg,thread=multi", "kvm": "kvm"}[os.environ.get("GWB_ACCEL", "tcg")]  # the CI run uses KVM
(R / "provenance.txt").write_text(f"accel {ACCEL}\nbase {IMG.name} sha256 {IMG_SHA}\nseed.iso sha256 {sha(R / 'seed.iso')}\n"
                                  + "".join(f"{p.name} sha256 {sha(p)}\n" for p in [seed / "gwb.sh", *extra])
                                  + ("net none\n" if NONET else "") + (f"grow {int(GROW)}G\n" if GROW else "")
                                  + (f"fwd {Path(FWD).name} sha256 {sha(FWD)}\ndeny sha256 {sha(DENY)}\n"
                                     f"seconds {SECONDS}\n" if FWD else ""))
lock = os.environ.get("GWB_LOCK")  # optional flock file, so two heavy runs never share a host
cmd = (["timeout", "-k", "30", SECONDS] if FWD else []) + (["flock", "-E", "200", "-w", "3000", lock] if lock else []) + [
       "timeout", "-k", "30", SECONDS, "qemu-system-x86_64", "-machine", "q35", "-accel", ACCEL, "-cpu", "max",
       "-smp", "4", "-m", "2048", "-nodefaults", "-display", "none", "-serial", f"file:{R / 'serial.log'}",
       *([] if NONET else ["-netdev", NET, "-device", "virtio-net-pci,netdev=n0,romfile="]),
       "-no-reboot",
       "-drive", f"file={R / 'root.qcow2'},if=none,id=root,format=qcow2", "-device", "virtio-blk-pci,drive=root,bootindex=0",
       "-drive", f"file={R / 'seed.iso'},if=virtio,format=raw,readonly=on",
       "-drive", f"file={data},if=virtio,format=raw,readonly=on",
       "-drive", f"file={out},if=none,id=out,format=raw", "-device", "virtio-blk-pci,drive=out,serial=gwbout"]
rc = subprocess.run(cmd).returncode
print("qemu rc", rc)
if rc == 200:
    sys.exit(200)   # flock: the lock was busy, nothing ran
dest = R / "out"
try:
    with tarfile.open(out) as t:
        t.extractall(dest, filter="data")
    files = sorted(p.name for p in dest.rglob("*") if p.is_file())
    print("extracted:", files)
    if not files:   # a zeroed disk opens as an empty archive without an error: no tar stream came out
        raise ValueError("the output disk holds no archive")
except Exception as e:
    print("no output:", e)
    print("\n".join((R / "serial.log").read_text(errors="replace").splitlines()[-30:]))
    sys.exit(3)
if rc != 0:
    sys.exit(rc)   # 200 from flock: the lock was busy; 124 from timeout: the guest did not power off in time
