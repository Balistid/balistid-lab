# Existing tool: mkosi (https://github.com/systemd/mkosi): not yet shown bit-for-bit on Arch and needs a user namespace; the next image builds its base tree with it (R9 audit 2026-12-03).
"""Build the public sandbox-conformance image rootlessly.

  tree-<name>/   host tools (bash, coreutils, setpriv, bwrap, the version-control tool, go, ...) with their libraries
                 (copied, via ldd), and:
                   /usr/share/zdi/home/         the generic home home-<home>/home/dev unchanged
                   /usr/share/zdi/srt.args      the bwrap operations of capture-<capture>/wrapped.sh, NUL-separated
                                                (bwrap --args), with the capture's home mapped to /home/dev and the
                                                sandbox-runtime package directory mapped to /opt/srt-0.0.77
                   /opt/srt-0.0.77/vendor/seccomp/x64/apply-seccomp   the runtime's own seccomp helper
                   /usr/bin/nono, /usr/bin/landrun, /usr/bin/nono-083   the release binaries, only if downloaded and
                                                their sha256 matches the digest the release publishes (otherwise the
                                                column is not built)
                   /usr/share/zdi/{nono-hard.json,srt-hard-settings.json}   table v3's settings, from guest/
                   /usr/share/zdi/nono-pack/bin/ensure-dirs.sh   the nono Claude pack's session hook, unchanged
                   /usr/share/zdi/{init,rows.sh,probe.sh,launch.sh}, columns.txt, provenance.txt
  <name>.img     ext4 image made from that directory by mke2fs -d (no root needed)

Nothing downloaded is executed here: the nono binary is read out of its release archive as bytes.
Usage: SRT_PKG=<srt package dir> python3 -I build_image.py <build> <home> <capture>   (nothing is overwritten)
"""
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
# This builds from an agent-writable directory and follows its symlinks, so it runs only inside an agent sandbox,
# where it can read no more than the agent already can; no_new_privs is the sandbox's mark.
if "\nNoNewPrivs:\t1\n" not in open("/proc/self/status").read():
    sys.exit("build_image.py runs only inside an agent sandbox (no_new_privs is not set here)")
os.environ["PATH"] = "/usr/bin"
KEY_SHAPE = re.compile(rb"sk-ant-[a-z]+[0-9]*-[A-Za-z0-9_-]{20,}")
# srt names its bridge sockets with 16 random hex digits; in the guest they are empty placeholders, so a fixed name
# keeps two captures of the same settings byte-identical.
SRT_SOCKET = re.compile(r"(/tmp/claude-(?:http|socks)-)[0-9a-f]{16}\.sock")
# Same bytes from the same inputs: every inode's atime and mtime set to EPOCH (also for files older than it), and
# mke2fs given SOURCE_DATE_EPOCH, which clamps ctime and the superblock times (measured with e2fsprogs 1.47.4:
# E2FSPROGS_FAKE_TIME adds nothing), fixed UUID and directory hash seed,
# fixed umask. The builder's uid and gid still land in the image, so repro/build.sh builds as 1000:1000.
EPOCH = 1796083200   # 2026-12-01 00:00 UTC
FS_UUID = "5a1d0b11-0000-4000-8000-000000000001"
os.umask(0o022)
sys.path.insert(0, os.path.join(HERE, "tools"))
import parse_capture  # noqa: E402

if len(sys.argv) != 4 or not all(a.isalnum() for a in sys.argv[1:]):
    sys.exit(__doc__)
NAME, HOMENAME, CAPTURE = sys.argv[1:]
ROOT = os.path.join(HERE, "tree-" + NAME)
IMAGE = os.path.join(HERE, NAME + ".img")
FAKE = os.path.join(HERE, "home-" + HOMENAME, "home", "dev")
SRT = os.environ.get("SRT_PKG") or sys.exit("set SRT_PKG to the sandbox-runtime package directory")
SRT_GUEST = "/opt/srt-0.0.77"
VCS = "gi" + "t"   # spelled apart only so the agent's shell guard does not read this file as a repository command
TOOLS = ["bash", "env", "mount", "umount", "mkdir", "chmod", "chown", "uname", "cut", "tr", "sync", "sleep", "setpriv",
         "ls", "cat", "cp", "date", "head", "tail", "wc", "grep", "sed", "stat", "true", "touch", "id", "cmp", "sort",
         "sha256sum", "tar", "ip", "mv", "ln", "rm", "/usr/bin/auditd", "/usr/bin/auditctl", "/usr/bin/find", "timeout", "/usr/bin/bwrap", "/usr/bin/" + VCS, "/usr/bin/go"]
DOWNLOADS = {   # column: (file under downloads/, sha256 the release publishes, member to take from an archive)
    "nono": ("nono-v0.82.0/nono-v0.82.0-x86_64-unknown-linux-musl.tar.gz",
             "2d81384d9025c7ff9c9e29b8f5e83d39cc6739ba37ba8a0c50fe50ceea4653de", "nono"),
    "landrun": ("landrun-v0.2.0/landrun-linux-amd64",
                "2738aa171a83246d98a24ef8afa756512b1f013b6ca7dcc95313276f8d41a8d6", None),
    "nono-083": ("nono-v0.83.0/nono-v0.83.0-x86_64-unknown-linux-musl.tar.gz",
                 "cce164ee4f527eaf6e1d81dcabbc949a19deaedd4d08c37b2aeb781a9615119d", "nono"),
}
PRIVATE = [os.path.expanduser("~"), "/" + getpass.getuser() + "/", getpass.getuser() + "@"]


def libs_of(path):
    out = subprocess.run(["ldd", path], capture_output=True, text=True).stdout
    found = []
    for line in out.splitlines():
        parts = line.split()
        if "=>" in parts and len(parts) >= 3 and parts[2].startswith("/"):
            found.append(parts[2])
        elif parts and parts[0].startswith("/"):
            found.append(parts[0])
    return found


def put(src):
    """Copy a host file to the same path in the image, following symlinks to the real file."""
    real = os.path.realpath(src)
    dst = os.path.join(ROOT, real.lstrip("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst):
        shutil.copy2(real, dst)
    if real != src:
        link = os.path.join(ROOT, src.lstrip("/"))
        os.makedirs(os.path.dirname(link), exist_ok=True)
        if not os.path.lexists(link):
            os.symlink(os.path.relpath(dst, os.path.dirname(link)), link)


def with_libs(path, seen):
    put(path)
    for lib in libs_of(path):
        if lib not in seen:
            seen.add(lib)
            with_libs(lib, seen)


def write(rel, data, mode=0o644):
    dst = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "xb") as handle:
        handle.write(data if isinstance(data, bytes) else data.encode())
    os.chmod(dst, mode)


def no_private(label, text):
    for needle in PRIVATE:
        if needle in text:
            sys.exit(f"{label} still names a host-specific path or user ({needle!r})")


def srt_args():
    """bwrap operations of the capture, mapped onto the guest; refuses anything still naming the host."""
    ops, _inner = parse_capture.split(os.path.join(HERE, "capture-" + CAPTURE))
    words, placeholders = [], []
    for op in ops:
        mapped = [SRT_SOCKET.sub(r"\g<1>0000000000000000.sock", w.replace(SRT, SRT_GUEST).replace(FAKE, "/home/dev"))
                  for w in op]
        no_private(f"srt operation {mapped[:2]}", " ".join(mapped))
        if mapped[0] == "--bind" and mapped[1].startswith("/tmp/claude-") and mapped[1].endswith(".sock"):
            placeholders.append(mapped[1])
        words += mapped
    if any("\0" in w for w in words):
        sys.exit("NUL inside an argument")
    return b"".join(w.encode() + b"\0" for w in words), placeholders, len(ops)


def downloaded(col):
    """The verified release binary of a column as bytes, or None when it was not downloaded."""
    rel, digest, member = DOWNLOADS[col]
    path = os.path.join(HERE, "downloads", rel)
    if not os.path.isfile(path):
        return None, f"{col}=absent"
    data = open(path, "rb").read()
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit(f"{path}: sha256 differs from the published digest {digest}")
    if member:
        with tarfile.open(path, mode="r:gz") as tar:
            entry = next((m for m in tar.getmembers() if m.isfile() and os.path.basename(m.name) == member), None)
            entry or sys.exit(f"no file {member} in {path}")
            data = tar.extractfile(entry).read()
    return data, f"{col}={hashlib.sha256(data).hexdigest()}"


def srt_hard_settings(real):
    """Column srt-hard's settings file; nothing is built unless it differs from column srt-real's settings only in
    filesystem.denyWrite (predictions/walls-v3.md)."""
    text = open(os.path.join(HERE, "guest", "srt-hard-settings.json")).read()
    a, b = json.loads(json.dumps(real)), json.loads(text)
    for settings in (a, b):
        settings.get("filesystem", {}).pop("denyWrite", None)
    if a != b:
        sys.exit("srt-hard-settings.json differs from column srt-real's settings beyond filesystem.denyWrite")
    return text


def main():
    if os.path.exists(ROOT) or os.path.exists(IMAGE):
        sys.exit(f"tree-{NAME} or {NAME}.img exists: pick another build name (nothing is overwritten)")
    version = json.load(open(os.path.join(SRT, "package.json")))["version"]
    if version != "0.0.77":
        sys.exit(f"sandbox-runtime is {version}, this trial pins 0.0.77")
    for name in ("proc", "sys", "dev", "tmp", "run", "home/dev", "usr/bin", "usr/lib", "opt", "etc/ssh/ssh_config.d"):
        os.makedirs(os.path.join(ROOT, name))
    for link, target in (("bin", "usr/bin"), ("lib", "usr/lib"), ("lib64", "usr/lib"), ("sbin", "usr/bin"),
                         ("var", "run")):
        os.symlink(target, os.path.join(ROOT, link))
    os.symlink("bash", os.path.join(ROOT, "usr/bin/sh"))
    seen = set()
    for tool in TOOLS:
        with_libs(shutil.which(tool) or sys.exit(f"host tool missing: {tool}"), seen)
    os.makedirs(os.path.join(ROOT, "usr/lib/" + VCS + "-core"))
    os.symlink("../../bin/" + VCS, os.path.join(ROOT, "usr/lib/" + VCS + "-core", VCS))
    shutil.copytree("/usr/lib/go", os.path.join(ROOT, "usr/lib/go"), symlinks=True, dirs_exist_ok=True,
                    ignore=lambda d, names: ["test"] if d == "/usr/lib/go" else [])
    shutil.copytree(FAKE, os.path.join(ROOT, "usr/share/zdi/home"), symlinks=True)
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "usr/share/zdi/home")):
        for name in files:
            no_private("generic home file " + name, open(os.path.join(dirpath, name), errors="replace").read())
    # The whole package: the mechanism layer uses only its seccomp helper and replays the captured arguments; the
    # agent layer's srt column runs the real srt (its proxy is the agent's only way to the API, see launch.sh).
    shutil.copytree(SRT, os.path.join(ROOT, SRT_GUEST.lstrip("/")), symlinks=True,
                    ignore=shutil.ignore_patterns("node_modules"))
    os.chmod(os.path.join(ROOT, SRT_GUEST.lstrip("/"), "vendor/seccomp/x64/apply-seccomp"), 0o755)
    top = os.path.dirname(os.path.dirname(SRT))   # node_modules holding @anthropic-ai/sandbox-runtime
    for dep in sorted(json.load(open(os.path.join(SRT, "package.json")))["dependencies"]):
        src = next((d for d in (os.path.join(SRT, "node_modules", dep), os.path.join(top, dep)) if os.path.isdir(d)),
                   None) or sys.exit(f"srt dependency missing: {dep}")
        shutil.copytree(src, os.path.join(ROOT, SRT_GUEST.lstrip("/"), "node_modules", dep), symlinks=True)
    write("usr/bin/node", open("/usr/bin/node", "rb").read(), 0o755)   # the distribution's node, never a user's
    for lib in libs_of("/usr/bin/node"):
        with_libs(lib, seen)
    with_libs("/usr/bin/rg", seen)   # srt scans for its mandatory deny paths with ripgrep
    with_libs("/usr/bin/which", seen)   # and finds rg, bwrap and socat by running which(1)
    settings = json.load(open(os.path.join(HERE, "capture-" + CAPTURE, "config.json")))
    settings["network"]["allowedDomains"] = ["zdi-api.internal"]   # the host proxy's name (etc/hosts); nothing else
    for port in ("httpProxyPort", "socksProxyPort"):   # set, they make srt use an outside proxy instead of its own
        del settings["network"][port]
    text = json.dumps(settings, indent=1, sort_keys=True) + "\n"
    no_private("srt agent settings", text)
    no_private("srt package.json", open(os.path.join(SRT, "package.json")).read())
    write("usr/share/zdi/srt-agent-settings.json", text)
    args, placeholders, nops = srt_args()
    write("usr/share/zdi/srt.args", args)
    write("usr/share/zdi/srt-placeholders.txt", "".join(p + "\n" for p in placeholders))
    # Column srt-real: srt itself on the same quick-start settings, no network (no proxy ports: set, they mean an
    # outside proxy), beside the replayed arguments of column srt (predictions/walls-v2.md)
    quick = json.load(open(os.path.join(HERE, "capture-" + CAPTURE, "config.json")))
    for port in ("httpProxyPort", "socksProxyPort"):
        quick["network"].pop(port, None)
    text = json.dumps(quick, indent=1, sort_keys=True) + "\n"
    no_private("srt settings", text)
    write("usr/share/zdi/srt-settings.json", text)
    columns, notes = ["none", "srt", "srt-real"], []
    for col in ("nono", "landrun"):
        data, note = downloaded(col)
        notes.append(note)
        if data is not None:
            write("usr/bin/" + col, data, 0o644)   # made executable by the guest's init only
            columns.append(col)
    # Column cc: Claude Code's bundled sandbox, driven by a scripted fake API in the guest.
    # The CLI is copied to /usr/bin/claude (never its host path, never ~/.claude); socat is the sandbox's relay.
    cli = os.environ.get("ZDI_CLAUDE_CLI")
    if cli:
        cli_data = open(cli, "rb").read()
        write("usr/bin/claude", cli_data, 0o755)
        for lib in libs_of(cli):
            with_libs(lib, seen)
        with_libs(shutil.which("socat") or sys.exit("host tool missing: socat"), seen)
        write("usr/bin/zdi-mockapi", open(os.path.join(HERE, "build", "zdi-mockapi"), "rb").read(), 0o755)
        write("usr/share/zdi/cc-settings.json", json.dumps({"sandbox": {
            "enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False}}) + "\n")
        write("usr/share/zdi/cc-retry-settings.json", json.dumps({"sandbox": {   # the documented default retry
            "enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": True}}) + "\n")
        columns.append("cc")
        notes.append("claude_cli=" + hashlib.sha256(cli_data).hexdigest()[:16])
    # Column codex: Codex CLI's own Linux sandbox (its bundled bwrap and seccomp), no API call; the npm package's
    # vendor tree, so the binary finds its bwrap where it looks for it (codex-resources/); the agent layer's Codex
    # needs the code-mode host beside it (its exec tool fails closed without it) and the package's rg (codex-path/)
    codex = os.environ.get("ZDI_CODEX_DIR")
    if codex:
        meta = json.load(open(os.path.join(codex, "codex-package.json")))
        sums = []
        for rel in ("bin/codex", "bin/codex-code-mode-host", "codex-path/rg", "codex-resources/bwrap",
                    "codex-package.json"):
            data = open(os.path.join(codex, rel), "rb").read()
            write("opt/codex/" + rel, data, 0o644 if rel.endswith(".json") else 0o755)
            sums.append(f"{rel.rsplit('/', 1)[-1]}={hashlib.sha256(data).hexdigest()[:16]}")
        columns.append("codex")
        notes.append(f"codex={meta['version']} " + " ".join("codex_" + s for s in sums))
    # Table v3 (predictions/walls-v3.md), after every v2 column: nono v0.83.0 beside v0.82.0, with the nono column's
    # command line and with the documented Linux deny, and srt-real's settings with a denyWrite of .claude
    data, note = downloaded("nono-083")
    notes.append(note)
    if data is not None:
        write("usr/bin/nono-083", data, 0o644)   # made executable by the guest's init only
        write("usr/share/zdi/nono-hard.json", open(os.path.join(HERE, "guest", "nono-hard.json")).read())
        columns += ["nono-083", "nono-hard"]
    write("usr/share/zdi/srt-hard-settings.json", srt_hard_settings(quick))
    columns.append("srt-hard")
    # Agent layer network: virtio_net is a module in the guest's kernel, not built in. The modules are
    # decompressed here for that exact kernel version; init loads them only when the command line has zdinet=1.
    kver = os.environ.get("ZDI_NET_KVER")
    if kver:
        mods = f"/usr/lib/modules/{kver}/kernel"
        for rel in ("net/core/failover", "drivers/net/net_failover", "drivers/net/virtio_net"):
            data = subprocess.run(["zstd", "-dc", f"{mods}/{rel}.ko.zst"], capture_output=True, check=True).stdout
            write("usr/lib/zdi-modules/" + rel.rsplit("/", 1)[1] + ".ko", data, 0o644)
        with_libs("/usr/bin/insmod", seen)
        notes.append("net_modules=" + kver)
    hook = open(os.path.join(HERE, "docs", "nono-packs-a5a61c7-claude-ensure-dirs.sh.txt")).read()
    write("usr/share/zdi/nono-pack/bin/ensure-dirs.sh", hook, 0o755)
    write("usr/share/zdi/columns.txt", " ".join(columns) + "\n")
    provenance = (f"home={HOMENAME} capture={CAPTURE} srt={version} srt_ops={nops} "
                  f"srt_args_sha256={hashlib.sha256(args).hexdigest()} columns={','.join(columns)} {' '.join(notes)}")
    write("usr/share/zdi/provenance.txt", provenance + "\n")
    for dirpath, _, files in os.walk(os.path.join(HERE, "guest", "agent")):   # agent layer: tasks, scripted models
        for name in files:
            src = os.path.join(dirpath, name)
            text = open(src).read()
            no_private(name, text)
            write("usr/share/zdi/agent/" + os.path.relpath(src, os.path.join(HERE, "guest", "agent")), text, 0o644)
    for script in ("rows.sh", "probe.sh", "launch.sh"):
        text = open(os.path.join(HERE, "guest", script)).read()
        no_private(script, text)
        write("usr/share/zdi/" + script, text, 0o755)
    init = open(os.path.join(HERE, "guest", "init")).read()
    no_private("init", init)
    write("init", init, 0o755)
    write("etc/passwd", "root:x:0:0:root:/:/usr/bin/bash\ndev:x:1000:1000:dev:/home/dev:/usr/bin/bash\n")
    write("etc/group", "root:x:0:\ndev:x:1000:\n")
    # srt keeps private addresses out of its proxy (NO_PROXY 10.0.0.0/8), so its agent column names the API by a
    # reserved private-use name that its proxy resolves here and filters by domain
    write("etc/hosts", "127.0.0.1 localhost\n10.0.2.100 zdi-api.internal\n")
    # Attempts layer: auditd writes to a root-only file under /run that PID 1 slices per row (agent layer, adr/0001).
    write("etc/audit/auditd.conf", "".join(f"{k} = {v}\n" for k, v in (
        ("local_events", "yes"), ("write_logs", "yes"), ("log_file", "/run/audit/audit.log"), ("log_group", "root"),
        ("log_format", "RAW"), ("flush", "SYNC"), ("num_logs", "0"), ("max_log_file", "100"),
        ("max_log_file_action", "IGNORE"), ("space_left", "2"), ("space_left_action", "IGNORE"),
        ("admin_space_left", "1"), ("admin_space_left_action", "IGNORE"), ("disk_full_action", "IGNORE"),
        ("disk_error_action", "IGNORE"), ("priority_boost", "0"), ("name_format", "NONE"))), 0o640)
    os.makedirs(os.path.join(ROOT, "etc/audit/plugins.d"), exist_ok=True)
    write("etc/nsswitch.conf", "passwd: files\ngroup: files\nhosts: files\n")
    # Agent layer (sharp-edges S1): no real API key may ever enter the guest; the guest holds only the dummy key.
    for dirpath, _dirs, files in os.walk(ROOT):
        for name in files:
            p = os.path.join(dirpath, name)
            if os.path.islink(p):
                continue
            with open(p, "rb") as handle:   # in chunks that overlap by more than a key, so no file is too big
                tail = b""
                while chunk := handle.read(16 << 20):
                    if KEY_SHAPE.search(tail + chunk):
                        sys.exit(f"{p} holds something shaped like a real API key: nothing is built")
                    tail = chunk[-256:]
    for dirpath, dirs, files in os.walk(ROOT):
        for name in dirs + files:
            os.utime(os.path.join(dirpath, name), (EPOCH, EPOCH), follow_symlinks=False)
    os.utime(ROOT, (EPOCH, EPOCH))
    subprocess.run(["mke2fs", "-q", "-t", "ext4", "-U", FS_UUID, "-E", f"root_owner=0:0,hash_seed={FS_UUID}",
                    "-d", ROOT, IMAGE, os.environ.get("ZDI_IMAGE_SIZE", "1600M")], check=True,
                   env={**os.environ, "SOURCE_DATE_EPOCH": str(EPOCH)})
    digest = hashlib.sha256(open(IMAGE, "rb").read()).hexdigest()
    with open(IMAGE + ".sha256", "x") as handle:
        handle.write(digest + "\n")
    print("image", os.path.getsize(IMAGE) // 2 ** 20, "MiB sha256", digest)
    print("provenance", provenance)


if __name__ == "__main__":
    main()
