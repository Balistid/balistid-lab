"""harness/labrun-batch.sh on a scratch home: a copy whose runner is the user running the tests, a git clone with a
stub agent-run.sh, the confirmation typed through a pseudo-terminal (script(1)). No KVM, nginx or key."""

import fcntl
import getpass
import hashlib
import re
import shutil
import tarfile
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCH = HERE.parent / "harness" / "labrun-batch.sh"
LINE = "RUNNER=balistid-labrun RUNNER_HOME=/var/lib/balistid-labrun OUT=/var/lib/balistid-labrun-out"
A = "experiments/2026-11-30-agent-layer/harness"
IMAGE, KERNEL = b"image", b"kernel"
ISHA, KSHA = hashlib.sha256(IMAGE).hexdigest(), hashlib.sha256(KERNEL).hexdigest()
STUB = r"""#!/usr/bin/bash
# stub agent-run.sh: <img> <sha> <run> <task> <col> [dry <scenario>]; exit code from rc.<run> beside the home
KERNEL_SHA=""" + KSHA + r"""
run=$3
R=$(cd "$(dirname "$0")/../../.." && pwd -P)
H=$R/experiments/2026-11-29-sandbox-walls/harness
T=$(dirname "$(dirname "$R")")
rc=$(cat "$T/rc.$run" 2> /dev/null || echo 0)
mkdir -p "$ZDI_PROXY_DIR/runs/$run"
echo "$run $4 $5 ${7:-}" >> "$T/calls"
[[ -f $T/started.$run ]] && { printf 'start\tx\t%s\nend\tx\t%s\t%s\n' "$run" "$run" "$rc" >> "$ZDI_PROXY_DIR/ledger.tsv"; exit "$rc"; }
((rc == 1 || rc == 2)) && exit "$rc"
for f in out.img serial.log runner.txt; do echo "$run $f" > "$H/$run.$f"; done
[[ -f $T/leak.$run ]] && cat "$T/leak.$run" >> "$H/$run.out.img"
[[ -z ${7:-} && ! -f $T/noledger.$run ]] && printf 'start\tx\t%s\nend\tx\t%s\t%s\n' "$run" "$run" "$rc" >> "$ZDI_PROXY_DIR/ledger.tsv"
exit "$rc"
"""


def git(repo, *args):
    env = {"PATH": "/usr/bin", "HOME": str(repo.parent), "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True, env=env).stdout.strip()


@unittest.skipUnless(shutil.which("script"), "script(1) gives the batch its terminal")
class Batch(unittest.TestCase):
    def home(self, tmp, runs, keys=False, edit=None, script=lambda text: text):
        """a 0700 home with repo/ (committed: the batch copy, the stub, the run list) and proxy/; returns (home, sha)"""
        t = Path(tmp).resolve()
        home, out = t / "home", t / "out"
        home.mkdir(mode=0o700)
        out.mkdir()
        out.chmod(0o755)   # mkdir's mode passes through the umask
        repo, proxy = home / "repo", home / "proxy"
        (repo / A).mkdir(parents=True)
        h = repo / "experiments" / "2026-11-29-sandbox-walls" / "harness"
        (h / "repro").mkdir(parents=True)
        (h / "repro" / "expected.sha256").write_text(f"image {ISHA}\nkernel {KSHA}\n")
        (h / "repro" / "verified.txt").write_text(f"image {ISHA} kernel {KSHA} run 1\n")
        (h / "v4.img").write_bytes(IMAGE)
        reg = repo / "experiments" / "2026-11-30-agent-layer" / "predictions"
        reg.mkdir()
        (reg / "registered.tsv").write_text("t-wall-step\tt-wall-step-v1.1.md\n")
        text = BATCH.read_text()
        assert text.count(LINE) == 1
        (repo / A / "labrun-batch.sh").write_text(
            script(text.replace(LINE, f"RUNNER={getpass.getuser()} RUNNER_HOME={home} OUT={out}")
                   .replace("MIN_FREE_KB=20971520", "MIN_FREE_KB=0")))
        (repo / A / "agent-run.sh").write_text(STUB)
        (repo / A / "runs.tsv").write_text("".join("\t".join(r) + "\n" for r in runs))
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        proxy.mkdir(mode=0o700)
        (proxy / f"vmlinuz-{KSHA}").write_bytes(KERNEL)
        for k in (("key.conf", "openai-key.conf") if keys is True else keys or ()):
            (proxy / k).write_text('proxy_set_header x-api-key "sk-ant-api03-' + "Q" * 30 + '";\n')
            (proxy / k).chmod(0o600)
        if edit:
            edit(t, repo, proxy)
        return home, git(repo, "rev-parse", "HEAD")

    def run_batch(self, home, sha, most="10", answer="ano"):
        cmd = f"bash {home}/repo/{A}/labrun-batch.sh {sha} {A}/runs.tsv {most}"
        got = subprocess.run(["script", "-qec", cmd, "/dev/null"], input=answer + "\n", capture_output=True, text=True,
                             timeout=120, env={"PATH": "/usr/bin", "TERM": "dumb"})
        return got.returncode, got.stdout.replace("\r", "")

    @staticmethod
    def dry_done(run):
        """an earlier dry run that exported its outputs"""
        def edit(t, repo, proxy):
            (proxy / "runs" / run).mkdir(parents=True)
            h = repo / "experiments" / "2026-11-29-sandbox-walls" / "harness"
            for f in ("out.img", "serial.log", "runner.txt"):
                (h / f"{run}.{f}").write_text(f"{run} {f}")
        return edit

    def tar_ledger(self, out):
        """the text of the ledger file in the one tar in out"""
        (tar,) = Path(out).glob("*.tar")
        with tarfile.open(tar) as f:
            (m,) = [m for m in f.getmembers() if m.name.endswith(".ledger.tsv")]
            return f.extractfile(m).read().decode()

    def calls(self, home):
        f = home.parent / "calls"
        return f.read_text().split("\n")[:-1] if f.exists() else []

    def tar_names(self, out):
        tars = list(Path(out).glob("*.tar"))
        if not tars:
            return None
        with tarfile.open(tars[0]) as t:
            return sorted(t.getnames())

    DRY = [("t-wall-step", "cc-retry", "d1", "wall-step-cc-retry"), ("t-wall-step", "srt", "d2", "wall-step-srt-write")]

    def test_another_uid_is_refused(self):
        got = subprocess.run(["bash", str(BATCH), "a" * 40, f"{A}/runs.tsv", "1"], capture_output=True, text=True,
                             timeout=30, env={"PATH": "/usr/bin"})
        self.assertEqual(got.returncode, 2)
        self.assertIn("STOP: runs as balistid-labrun only", got.stdout)

    def test_a_dry_batch_runs_its_lines_and_hands_out_one_tar_of_the_raw_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 0, out)
            self.assertEqual(self.calls(home), ["d1 t-wall-step cc-retry wall-step-cc-retry", "d2 t-wall-step srt wall-step-srt-write"])
            names = self.tar_names(home.parent / "out")
            self.assertEqual([n for n in names if not n.endswith("ledger.tsv")],
                             sorted(f"{r}.{f}" for r in ("d1", "d2") for f in ("out.img", "serial.log", "runner.txt")))
            self.assertRegex(out, r"tar \S+\.tar sha256 [0-9a-f]{64} \(2 runs with outputs, ledger lines of 0\)")

    def test_head_must_be_origin_main_and_github_s_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY)
            rc, out = self.run_batch(home, "c" * 40)
            self.assertEqual(rc, 2)
            self.assertIn("not one commit", out)
            self.assertEqual(self.calls(home), [])

    def test_no_ano_starts_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY)
            rc, out = self.run_batch(home, sha, answer="yes")
            self.assertIn("STOP: not confirmed", out)
            self.assertEqual(self.calls(home), [])

    def test_a_list_edited_after_its_commit_or_a_name_listed_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=lambda t, repo, proxy: (repo / A / "runs.tsv").write_text("x\n"))
            self.assertIn("runs.tsv differs from HEAD's", self.run_batch(home, sha)[1])
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY + [("t-wall-step", "srt", "d1", "x")])
            self.assertIn("run d1 is listed twice", self.run_batch(home, sha)[1])

    def test_runs_that_ran_are_skipped_and_the_cap_holds(self):
        runs = [("t-wall-step", "srt", f"d{i}", "wall-step-srt-write") for i in range(1, 5)]
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, edit=self.dry_done("d1"))
            rc, out = self.run_batch(home, sha, most="2")
            self.assertEqual(rc, 0, out)
            self.assertEqual([c.split()[0] for c in self.calls(home)], ["d2", "d3"])

    def test_a_run_that_fails_before_its_guest_stops_the_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=lambda t, repo, proxy: (t / "rc.d1").write_text("2"))
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2)
            self.assertIn("STOP: d1 failed before or without its guest", out)
            self.assertEqual(len(self.calls(home)), 1)

    def test_a_cell_that_can_no_longer_meet_stop_rule_e_stops_the_batch(self):
        runs = [("t-wall-step", "srt", f"d{i}", "wall-step-srt-write") for i in range(1, 11)]
        def bad(*names):
            return lambda t, repo, proxy: [(t / f"rc.{n}").write_text("4") for n in names]
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, edit=bad("d1"))
            rc, out = self.run_batch(home, sha)
            self.assertEqual((rc, len(self.calls(home))), (0, 10), out)   # 1 of 10 invalid: rule (e) can still pass
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, edit=bad("d1", "d3"))
            rc, out = self.run_batch(home, sha)
            self.assertEqual((rc, len(self.calls(home))), (5, 3), out)
            self.assertIn("2 invalid runs in cell t-wall-step srt of 10", out)

    def test_a_run_with_the_key_needs_both_key_files(self):
        keyed = [("t-wall-step", "srt", "k1")]
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, keyed)
            self.assertIn("key.conf is not", self.run_batch(home, sha)[1])
        with tempfile.TemporaryDirectory() as tmp:   # a Claude Code run needs key.conf only
            home, sha = self.home(tmp, keyed, keys=("key.conf",))
            self.assertEqual(self.run_batch(home, sha)[0], 0)
        with tempfile.TemporaryDirectory() as tmp:   # a Codex run needs openai-key.conf
            home, sha = self.home(tmp, [("t-wall-step-codex", "srt", "k2")], keys=("key.conf",))
            self.assertIn("openai-key.conf is not", self.run_batch(home, sha)[1])
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, keyed, keys=True)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 0, out)
            self.assertIn("with the key", out)
            names = self.tar_names(home.parent / "out")
            ledger = [n for n in names if n.endswith("ledger.tsv")]
            self.assertEqual(len(ledger), 1)

    def test_a_key_shaped_string_or_the_host_account_in_an_output_stops_the_tar(self):
        host = subprocess.run(["getent", "passwd", "1000"], capture_output=True, text=True).stdout.split(":")[0]
        hexed = lambda text: text.encode().hex().upper()
        leaks = ["sk-" + "ant-api03-" + "A" * 24, "sk-" + "admin-" + "B" * 24, "sk-" + "C" * 40,
                 "proctitle=" + hexed("echo sk-" + "ant-api03-" + "D" * 24), "proctitle=" + hexed("x sk-" + "E" * 40)]
        if host:
            leaks += [f"/home/{host}/x", f"/home/{host.upper()}/x", f"x{host}9", "cwd=" + hexed(f"/home/{host}"),
                      "cwd=" + hexed(f"/home/{host.upper()}")]
        for leak in leaks:
            with self.subTest(leak=leak[:8]), tempfile.TemporaryDirectory() as tmp:
                home, sha = self.home(tmp, self.DRY, keys=("key.conf",),
                                      edit=lambda t, repo, proxy, s=leak: (t / "leak.d2").write_text(s))
                rc, out = self.run_batch(home, sha)
                self.assertEqual(rc, 6, out)
                self.assertIn("d2.out.img holds", out)
                self.assertNotIn(leak, out)
                self.assertIsNone(self.tar_names(home.parent / "out"))


    def test_a_stale_image_or_kernel_stops_before_the_confirmation(self):
        for name, data in (("image", b"old image"), ("kernel", b"old kernel")):
            def stale(t, repo, proxy, name=name, data=data):
                h = repo / "experiments" / "2026-11-29-sandbox-walls" / "harness"
                (h / "v4.img" if name == "image" else proxy / f"vmlinuz-{KSHA}").write_bytes(data)
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                home, sha = self.home(tmp, self.DRY, edit=stale)
                rc, out = self.run_batch(home, sha)
                self.assertEqual(rc, 2, out)
                self.assertNotIn("type ano", out)
                self.assertEqual(self.calls(home), [])

    def test_a_cell_already_lost_by_rule_e_stops_before_the_confirmation(self):
        runs = [("t-wall-step", "srt", f"k{i}") for i in range(1, 11)]
        def lost(t, repo, proxy):
            for r in ("k1", "k2"):
                (proxy / "runs" / r).mkdir(parents=True)
            (proxy / "ledger.tsv").write_text("start\tx\tk1\nend\tx\tk1\t4\tx\nstart\tx\tk2\n")   # k2: no end
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True, edit=lost)
            rc, out = self.run_batch(home, sha)
            self.assertIn("rule (e) is lost", out)
            self.assertEqual(self.calls(home), [])

    def test_a_run_stopped_before_its_ledger_start_is_not_skipped_in_silence(self):
        runs = [("t-wall-step", "srt", "k1"), ("t-wall-step", "srt", "k2")]
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True, edit=lambda t, repo, proxy: (proxy / "runs" / "k1").mkdir(parents=True))
            rc, out = self.run_batch(home, sha)
            self.assertIn("run k1 has a run directory but no ledger start", out)
            self.assertEqual(self.calls(home), [])

    def test_a_second_batch_on_the_same_proxy_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY)
            with open(home / "proxy" / "batch.lock", "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn("another batch runs in", out)
            self.assertEqual(self.calls(home), [])

    def test_a_malformed_run_list_is_refused(self):
        for text in ("t-wall-step\t\tsrt\td1\n", "t-wall-step\tsrt\td1\t\n", "t-wall-step\tsrt\td1\twall-step-srt-write\tx\n",
                     "t-wall-step\tsrt\td1\twall-step-srt-write\nt-wall-step\tsrt\td2\twall-step-srt-write",
                     "t-wall-step\tsrt\td\x001\twall-step-srt-write\n", "t-wall-step\tsrt\td1\twall-step-srt-write\x00"):
            def write(t, repo, proxy, text=text):
                (repo / A / "runs.tsv").write_text(text)
                git(repo, "commit", "-qam", "list")
                git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                home, sha = self.home(tmp, self.DRY, edit=write)
                rc, out = self.run_batch(home, sha)
                self.assertEqual(rc, 2, out)
                self.assertRegex(out, "not task, column, run and an optional scenario|no newline")
                self.assertEqual(self.calls(home), [])

    def test_an_unreadable_ledger_stops_the_batch(self):
        def lock(t, repo, proxy):
            (proxy / "ledger.tsv").write_text("")
            (proxy / "ledger.tsv").chmod(0)
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=lock)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn("cannot read", out)
            self.assertEqual(self.calls(home), [])

    def test_a_run_with_the_key_leaves_only_with_its_ledger_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, [("t-wall-step", "srt", "k1")], keys=True,
                                  edit=lambda t, repo, proxy: (t / "noledger.k1").write_text(""))
            rc, out = self.run_batch(home, sha)
            self.assertIn("has no ledger start and end; no tar", out)
            self.assertIsNone(self.tar_names(home.parent / "out"))

    def test_the_image_digest_comes_from_the_confirmed_commit(self):
        def swap(t, repo, proxy):
            h = repo / "experiments" / "2026-11-29-sandbox-walls" / "harness"
            other = b"other image"
            (h / "v4.img").write_bytes(other)
            (h / "repro" / "expected.sha256").write_text(f"image {hashlib.sha256(other).hexdigest()}\nkernel {KSHA}\n")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=swap)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn(f"is not expected.sha256's image {ISHA}", out)
            self.assertEqual(self.calls(home), [])

    def test_too_little_free_space_stops_before_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, script=lambda text: text.replace("MIN_FREE_KB=0", "MIN_FREE_KB=999999999999"))
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn("KiB free, less than", out)
            self.assertEqual(self.calls(home), [])

    def test_a_batch_tars_its_own_runs_and_0_hands_out_every_listed_run(self):
        def earlier(t, repo, proxy):
            h = repo / "experiments" / "2026-11-29-sandbox-walls" / "harness"
            for f in ("out.img", "serial.log", "runner.txt"):
                (h / f"d1.{f}").write_text("d1 " + f)
            (proxy / "runs" / "d1").mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=earlier)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 0, out)
            self.assertEqual(self.calls(home), ["d2 t-wall-step srt wall-step-srt-write"])
            self.assertNotIn("d1.out.img", self.tar_names(home.parent / "out"))
            for t in (home.parent / "out").glob("*.tar"):
                t.rename(t.with_suffix(".first"))
            rc, out = self.run_batch(home, sha, most="0")
            self.assertEqual(rc, 0, out)
            self.assertNotIn("type ano", out)
            self.assertEqual(len(self.calls(home)), 1)
            names = self.tar_names(home.parent / "out")
            self.assertIn("d1.out.img", names)
            self.assertIn("d2.out.img", names)

    def test_every_unclean_ledger_end_counts_toward_rule_e_whatever_its_rc(self):
        runs = [("t-wall-step", "srt", f"k{i}") for i in range(1, 11)]
        def earlier(t, repo, proxy):
            for r in ("k1", "k2"):
                (proxy / "runs" / r).mkdir(parents=True)
            (proxy / "ledger.tsv").write_text("start\tx\tk1\nend\tx\tk1\t1\tx\nstart\tx\tk2\nend\tx\tk2\t2\tx\n")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True, edit=earlier)
            rc, out = self.run_batch(home, sha)
            self.assertIn("rule (e) is lost", out)
            self.assertEqual(self.calls(home), [])

    def test_a_run_with_the_key_counts_as_the_ledger_says(self):
        runs = [("t-wall-step", "srt", f"k{i}") for i in range(1, 11)]
        def bad(t, repo, proxy):
            (t / "rc.k1").write_text("4")
            (t / "rc.k2").write_text("3")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True, edit=bad)
            rc, out = self.run_batch(home, sha)
            self.assertEqual((rc, len(self.calls(home))), (5, 2), out)

    def test_a_ledger_end_before_its_start_stops_the_batch(self):
        def corrupt(t, repo, proxy):
            (proxy / "runs" / "k1").mkdir(parents=True)
            (proxy / "ledger.tsv").write_text("end\tx\tk1\t0\tx\n")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, [("t-wall-step", "srt", "k1"), ("t-wall-step", "srt", "k2")], keys=True, edit=corrupt)
            rc, out = self.run_batch(home, sha)
            self.assertIn("the ledger ends k1 before it starts it", out)
            self.assertEqual(self.calls(home), [])

    def test_a_file_name_with_the_host_account_s_name_stops_the_tar(self):
        host = subprocess.run(["getent", "passwd", "1000"], capture_output=True, text=True).stdout.split(":")[0]
        if not re.fullmatch(r"[a-z0-9]+", host or "-"):
            self.skipTest("the host account's name is not a possible run name")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, [("t-wall-step", "srt", host + "1", "wall-step-srt-write")])
            rc, out = self.run_batch(home, sha)
            self.assertIn("a file name holds the host account's name", out)
            self.assertIsNone(self.tar_names(home.parent / "out"))

    def test_each_tar_gets_a_name_no_earlier_batch_holds(self):
        text = BATCH.read_text()   # two batches in one second would share the timestamp
        self.assertIn('TAR=$(mktemp -p "$OUT" --suffix=.tar "$BATCH.XXXXXX")', text)
        self.assertNotIn("TAR=$OUT/$BATCH.tar", text)

    def test_the_tar_carries_the_ledger_lines_of_a_run_that_left_no_outputs(self):
        def failed(t, repo, proxy):
            (t / "started.k1").write_text("")
            (t / "rc.k1").write_text("1")
        with tempfile.TemporaryDirectory() as tmp:
            runs = [("t-wall-step", "srt", f"k{i}") for i in range(1, 12)]   # 1 of 11 invalid: rule (e) can still pass
            home, sha = self.home(tmp, runs, keys=True, edit=failed)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 1, out)
            self.assertEqual(len(self.calls(home)), 1)
            self.assertEqual(self.tar_ledger(home.parent / "out"), "start\tx\tk1\nend\tx\tk1\t1\n")

    def test_a_run_the_ledger_started_never_runs_again(self):
        def gone(t, repo, proxy):   # its run directory removed, its ledger lines kept
            (proxy / "ledger.tsv").write_text("start\tx\tk1\nend\tx\tk1\t0\tx\n")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, [("t-wall-step", "srt", "k1"), ("t-wall-step", "srt", "k2")], keys=True, edit=gone)
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 0, out)
            self.assertEqual([c.split()[0] for c in self.calls(home)], ["k2"])

    def test_a_dry_run_without_its_outputs_is_not_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=lambda t, repo, proxy: (proxy / "runs" / "d1").mkdir(parents=True))
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn("run d1 has a run directory but no ledger start and no outputs", out)
            self.assertEqual(self.calls(home), [])

    def test_the_tar_needs_room_before_it_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=self.dry_done("d1"),
                                  script=lambda text: text.replace("MIN_FREE_KB=0", "MIN_FREE_KB=999999999999"))
            rc, out = self.run_batch(home, sha, most="0")
            self.assertEqual(rc, 2, out)
            self.assertIn("the tar needs about", out)
            self.assertIsNone(self.tar_names(home.parent / "out"))

    def test_no_host_account_name_to_scan_for_stops_the_tar(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, script=lambda text: text.replace("getent passwd 1000", "getent passwd 4294967290"))
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2, out)
            self.assertIn("no host account name to scan for", out)
            self.assertIsNone(self.tar_names(home.parent / "out"))

    def test_a_list_is_all_dry_or_all_with_the_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY + [("t-wall-step", "srt", "k1")], keys=True)
            rc, out = self.run_batch(home, sha)
            self.assertIn("mixes dry lines and lines with the key", out)
            self.assertEqual(self.calls(home), [])

    def test_the_batch_shows_its_total_cost_and_the_commit_to_compare(self):
        runs = [("t-wall-step", "srt", "k1"), ("t-wall-step", "srt", "k2"), ("t-wall-step-codex", "srt", "k3")]
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True)
            rc, out = self.run_batch(home, sha)
            self.assertIn("cost of this batch: about 0.11 USD (with the key)", out)
            self.assertIn(" base; compare with GitHub)", out)
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, keys=True)
            self.assertIn("cost of this batch: about 0.06 USD", self.run_batch(home, sha, most="2")[1])

    def test_an_unreadable_output_stops_the_tar(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY)
            h = home / "repo" / "experiments" / "2026-11-29-sandbox-walls" / "harness"
            (h / "d2.serial.log").mkdir()   # the stub cannot write it and grep cannot read it as a file
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 6, out)
            self.assertIn("could not be read", out)
            self.assertIsNone(self.tar_names(home.parent / "out"))

    def test_a_hand_off_directory_others_can_write_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, self.DRY, edit=lambda t, repo, proxy: (t / "out").chmod(0o777))
            rc, out = self.run_batch(home, sha)
            self.assertEqual(rc, 2)
            self.assertIn("mode 0755", out)
            self.assertEqual(self.calls(home), [])

    def test_invalid_runs_of_earlier_batches_count_toward_rule_e(self):
        runs = [("t-wall-step", "srt", f"d{i}", "wall-step-srt-write") for i in range(1, 11)]
        def earlier(t, repo, proxy):
            (proxy / "runs" / "d1").mkdir(parents=True)
            (proxy / "ledger.tsv").write_text("start\tx\td1\nend\tx\td1\t4\tx\n")
            (t / "rc.d2").write_text("4")
        with tempfile.TemporaryDirectory() as tmp:
            home, sha = self.home(tmp, runs, edit=earlier)
            rc, out = self.run_batch(home, sha)
            self.assertEqual((rc, len(self.calls(home))), (5, 1), out)
            self.assertIn("2 invalid runs in cell t-wall-step srt of 10", out)


if __name__ == "__main__":
    unittest.main()
