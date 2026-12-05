"""Checks of harness/agent-run.sh that need no KVM, nginx or key: where the key directory may be, and the pinned config."""

import getpass
import hashlib
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent / "harness"
SCRIPT = HARNESS / "agent-run.sh"
REPO = HERE.parents[2]
SHA = "0" * 64
RUNNER_LINE = "RUNNER=balistid-labrun RUNNER_HOME=/var/lib/balistid-labrun"


def as_runner(script, home):
    """a copy of agent-run.sh whose runner is the user running the tests, with this home"""
    text = script.read_text()
    assert text.count(RUNNER_LINE) == 1
    return text.replace(RUNNER_LINE, f"RUNNER={getpass.getuser()} RUNNER_HOME={home}")


def start(proxy_dir, *args):
    env = {"PATH": "/usr/bin", "ZDI_PROXY_DIR": str(proxy_dir), "ZDI_ACCEL": "tcg"}
    return subprocess.run(["/usr/bin/bash", str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=60)


class ProxyDir(unittest.TestCase):
    def test_a_directory_inside_the_repository_is_refused(self):
        with tempfile.TemporaryDirectory(dir=HERE) as inside:
            os.chmod(inside, 0o700)
            for mode in ([], ["dry", "work"]):
                with self.subTest(mode=mode):
                    got = start(inside, "img", SHA, "run", "t-work", "none", *mode)
                    self.assertEqual(got.returncode, 2)
                    self.assertIn("inside the repository", got.stdout)

    def test_a_directory_outside_passes_that_check(self):
        with tempfile.TemporaryDirectory() as outside:
            os.chmod(outside, 0o700)
            got = start(outside, "img", SHA, "run", "t-work", "none")
            self.assertNotIn("inside the repository", got.stdout)
            self.assertIn("STOP", got.stdout)   # the next check: no key.conf here

    def test_a_symlinked_directory_is_refused_with_a_trailing_slash_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"
            real.mkdir(mode=0o700)
            (Path(tmp) / "link").symlink_to(real)
            for given in ("link", "link/", "link//", "link/.", "link/./", "real/../link"):
                with self.subTest(given=given):
                    got = start(f"{tmp}/{given}", "img", SHA, "run", "t-work", "none")
                    self.assertEqual(got.returncode, 2)
                    self.assertIn("mode 0700", got.stdout)

    def test_a_directory_others_can_read_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            os.chmod(outside, 0o750)
            got = start(outside, "img", SHA, "run", "t-work", "none")
            self.assertEqual(got.returncode, 2)
            self.assertIn("mode 0700", got.stdout)


class KeyFile(unittest.TestCase):
    LINE = 'proxy_set_header x-api-key "' + "sk-ant-" + "api03-" + "A" * 25 + '";\n'

    def run_with(self, write):
        with tempfile.TemporaryDirectory() as proxy:
            os.chmod(proxy, 0o700)
            (Path(proxy) / "nginx.conf").write_bytes((HARNESS / "nginx.conf").read_bytes())
            write(Path(proxy) / "key.conf")
            return start(proxy, "img", SHA, "run", "t-work", "none").stdout

    def test_one_key_line_passes_the_key_checks(self):
        def write(key):
            key.write_text(self.LINE)
            key.chmod(0o600)
        self.assertNotIn("key.conf must", self.run_with(write))

    def test_more_than_the_key_line_is_refused(self):
        def write(key):
            key.write_text(self.LINE + "proxy_pass http://elsewhere;")
            key.chmod(0o600)
        self.assertIn("key.conf must be one line of the form proxy_set_header x-api-key", self.run_with(write))

    def test_a_symlinked_key_file_is_refused(self):
        def write(key):
            target = key.with_name("real.conf")
            target.write_text(self.LINE)
            target.chmod(0o600)
            key.symlink_to(target)
        self.assertIn("key.conf must be a regular file", self.run_with(write))


class OpenAIKeyFile(unittest.TestCase):
    """A -codex task reads nginx-openai.conf and openai-key.conf, never the Anthropic pair."""
    LINE = 'proxy_set_header Authorization "Bearer ' + "sk-" + "proj-" + "A" * 30 + '";\n'

    def run_with(self, text):
        with tempfile.TemporaryDirectory() as proxy:
            os.chmod(proxy, 0o700)
            (Path(proxy) / "nginx-openai.conf").write_bytes((HARNESS / "nginx-openai.conf").read_bytes())
            key = Path(proxy) / "openai-key.conf"
            key.write_text(text)
            key.chmod(0o600)
            return start(proxy, "img", SHA, "run", "t-direct-2-codex", "landrun").stdout

    def test_one_key_line_passes_the_key_and_config_checks(self):
        out = self.run_with(self.LINE)
        self.assertNotIn("openai-key.conf must", out)
        self.assertNotIn("not the reviewed one", out)
        self.assertIn("STOP", out)   # the next check: no git repository around the proxy dir

    def test_more_than_the_key_line_or_an_anthropic_line_is_refused(self):
        wrong_vendor = ('proxy_set_header Authorization "Bearer ' + "sk-" + "ant-" + "api03-" + "A" * 24 + '";\n',
                        'proxy_set_header Authorization "Bearer ' + "sk-" + "admin-" + "A" * 24 + '";\n')
        for text in (self.LINE + "proxy_pass http://elsewhere;", KeyFile.LINE, *wrong_vendor):
            with self.subTest(text=text[:30]):
                self.assertIn("openai-key.conf must be one line of the form proxy_set_header Authorization",
                              self.run_with(text))


class Registered(unittest.TestCase):
    """V4 on a scratch repository holding a copy of the script: origin/main, a committed and unchanged prediction."""

    def git(self, repo, *args):
        env = {"PATH": "/usr/bin", "HOME": str(repo.parent), "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True, env=env)

    def run_in(self, prepare, after=lambda repo: None):
        with tempfile.TemporaryDirectory() as tmp:
            repo, proxy = Path(tmp) / "repo", Path(tmp) / "proxy"
            harness = repo / "experiments" / "2026-11-30-agent-layer" / "harness"
            harness.mkdir(parents=True)
            (repo / "experiments" / "2026-11-29-sandbox-walls" / "harness").mkdir(parents=True)
            Path(tmp).chmod(0o700)
            (harness / "agent-run.sh").write_text(as_runner(SCRIPT, Path(tmp).resolve()))
            self.git(repo, "init", "-q")
            self.git(repo, "add", "-A")
            self.git(repo, "commit", "-qm", "base")
            prepare(repo)
            self.git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
            after(repo)
            proxy.mkdir(mode=0o700)
            (proxy / "nginx.conf").write_bytes((HARNESS / "nginx.conf").read_bytes())
            (proxy / "key.conf").write_text(KeyFile.LINE)
            (proxy / "key.conf").chmod(0o600)
            env = {"PATH": "/usr/bin", "ZDI_PROXY_DIR": str(proxy)}
            got = subprocess.run(["/usr/bin/bash", str(harness / "agent-run.sh"), "img", SHA, "run", "t-new", "none"],
                                 capture_output=True, text=True, env=env, timeout=60)
            return got.stdout, (proxy / "ledger.tsv").exists()

    def commit_prediction(self, repo, registered="t-new\tt-new-v2.md\n"):
        pred = repo / "experiments" / "2026-11-30-agent-layer" / "predictions" / "t-new-v2.md"
        pred.parent.mkdir()
        pred.write_text("predicted: 5 of 5\n")
        (pred.parent / "registered.tsv").write_text(registered)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-qm", "prediction")
        return pred

    def test_no_registered_definition_stops_the_run(self):
        for registered in (None, "t-other\tt-new-v2.md\n", "t-new\tt-new-v2.md\nt-new\tt-new.md\n", "t-new\t../x.md\n",
                           "t-new\tt-new-v2.md\nt-new\t\n", "t-new\tt-new-v2.md\textra\n", "t-new\tt-new-v2\x00.md\n"):
            with self.subTest(registered=registered):
                prepare = (lambda repo: None) if registered is None else \
                    (lambda repo, r=registered: self.commit_prediction(repo, r))
                out, ledger = self.run_in(prepare)
                self.assertIn("t-new has no registered definition", out)
                self.assertFalse(ledger)

    def test_a_registered_definition_that_is_not_committed_stops_the_run(self):
        out, ledger = self.run_in(lambda repo: self.commit_prediction(repo, "t-new\tt-new-v3.md\n"))
        self.assertIn("predictions/t-new-v3.md is not committed at HEAD", out)
        self.assertFalse(ledger)

    def test_a_committed_prediction_passes_v4(self):
        out, _ = self.run_in(self.commit_prediction)
        self.assertNotIn("predictions/t-new", out)
        self.assertNotIn("origin/main", out)
        self.assertRegex(out, r"no /dev/kvm|snapshot's kernel|kept kernel")   # stopped only after V4

    def test_a_prediction_edited_after_its_commit_stops_the_run(self):
        out, ledger = self.run_in(lambda repo: self.commit_prediction(repo).write_text("predicted: 4 of 5\n"))
        self.assertIn("differs from HEAD's", out)
        self.assertFalse(ledger)

    def test_the_v4_checks_run_no_program_the_repository_config_names(self):
        """agent-run.sh runs outside every sandbox and agents can write .git/config: nothing it names may run."""
        def plant(repo):
            pred = self.commit_prediction(repo)
            (repo / ".gitattributes").write_text("* filter=x diff=x\n")
            self.git(repo, "add", ".gitattributes")
            self.git(repo, "commit", "-qm", "attributes")
            marker = Path(keep) / "ran"   # outside run_in's directory, which is gone when it returns
            hook = Path(keep) / "hook.sh"
            hook.write_text(f"#!/usr/bin/bash\necho \"$0 $*\" >> {marker}\ncat\n")
            hook.chmod(0o755)
            for key in ("core.fsmonitor", "core.hooksPath", "core.pager", "filter.x.clean", "filter.x.smudge",
                        "filter.x.process", "diff.external", "diff.x.textconv", "core.sshCommand", "core.askPass"):
                self.git(repo, "config", key, str(hook))
            later = pred.stat().st_mtime + 60   # stat-dirty, same content: a status or diff would run the clean filter
            os.utime(pred, (later, later))
            return marker
        with tempfile.TemporaryDirectory() as keep:
            markers = []
            out, _ = self.run_in(lambda repo: markers.append(plant(repo)))
            self.assertNotIn("predictions/t-new", out)
            self.assertRegex(out, r"no /dev/kvm|snapshot's kernel|kept kernel")
            self.assertFalse(markers[0].exists(), markers[0].read_text() if markers[0].exists() else "")

    def test_every_exit_after_the_ledger_start_writes_its_end(self):
        text = SCRIPT.read_text()
        start = text.index("printf 'start")
        self.assertIn("trap 's=$?; eval \"$ON_EXIT\"' EXIT", text[start:])
        self.assertRegex(text[start:], r"nginx [^\n]*-s quit[^\n]*; eval \"\$ON_EXIT\"' EXIT")

    def test_a_registered_run_boots_only_a_verified_pair_before_its_ledger_line(self):
        text = SCRIPT.read_text()
        check = text.index('HEAD:experiments/2026-11-29-sandbox-walls/harness/repro/verified.txt')
        self.assertLess(text.index('"STOP: image is not $IMG_SHA"'), check)
        self.assertLess(check, text.index("printf 'start"))
        self.assertIn('grep -E "^image $IMG_SHA kernel $KERNEL_SHA( |\\$)" > /dev/null', text)

    def test_run_vm_boots_the_copy_it_hashed_and_refuses_an_unverified_image(self):
        text = (HARNESS.parent.parent / "2026-11-29-sandbox-walls" / "harness" / "run_vm.sh").read_text()
        self.assertIn('-drive "file=$RUN.img,format=raw', text)
        self.assertNotIn('file=$IMG.img', text)
        self.assertLess(text.index('IMAGE_SHA=$(sha256sum < "$RUN.img"'), text.index("qemu-system-x86_64"))
        self.assertIn("repro/verified.txt || [[ ${ZDI_EXPLORATORY:-} == 1 ]]", text)

    def test_an_edited_script_stops_the_run(self):
        def edit_script(repo):
            self.commit_prediction(repo)
            script = repo / "experiments" / "2026-11-30-agent-layer" / "harness" / "agent-run.sh"
            script.write_text(script.read_text() + "# edited\n")
        out, ledger = self.run_in(edit_script)
        self.assertIn("agent-run.sh differs from HEAD's", out)
        self.assertFalse(ledger)

    def test_a_head_ahead_of_origin_main_stops_the_run(self):
        out, ledger = self.run_in(self.commit_prediction,
                                  lambda repo: self.git(repo, "commit", "-q", "--allow-empty", "-m", "ahead"))
        self.assertIn("HEAD is not origin/main", out)
        self.assertFalse(ledger)


class Runner(unittest.TestCase):
    """a run with the key starts only as balistid-labrun, from its 0700 home; a dry run (no key) anywhere"""

    def test_a_run_with_the_key_as_another_uid_stops_before_v4(self):
        with tempfile.TemporaryDirectory() as proxy:
            os.chmod(proxy, 0o700)
            (Path(proxy) / "nginx.conf").write_bytes((HARNESS / "nginx.conf").read_bytes())
            (Path(proxy) / "key.conf").write_text(KeyFile.LINE)
            (Path(proxy) / "key.conf").chmod(0o600)
            got = start(proxy, "img", SHA, "run", "t-work", "none")
        self.assertEqual(got.returncode, 2)
        self.assertIn("STOP: a run with the key runs as balistid-labrun only", got.stdout)
        self.assertNotIn("origin/main", got.stdout)

    def test_the_runner_s_home_must_be_its_own_0700_directory_holding_the_proxy_and_the_clone(self):
        def run(home_mode, proxy_inside, repo_inside):
            with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as away:
                home = Path(tmp).resolve()
                home.chmod(home_mode)
                base = home if repo_inside else Path(away).resolve()
                harness = base / "repo" / "experiments" / "2026-11-30-agent-layer" / "harness"
                harness.mkdir(parents=True)
                (base / "repo" / "experiments" / "2026-11-29-sandbox-walls" / "harness").mkdir(parents=True)
                (harness / "agent-run.sh").write_text(as_runner(SCRIPT, home))
                proxy = (home if proxy_inside else Path(away).resolve()) / "proxy"
                proxy.mkdir(mode=0o700)
                (proxy / "nginx.conf").write_bytes((HARNESS / "nginx.conf").read_bytes())
                (proxy / "key.conf").write_text(KeyFile.LINE)
                (proxy / "key.conf").chmod(0o600)
                got = subprocess.run(["/usr/bin/bash", str(harness / "agent-run.sh"), "img", SHA, "run", "t-work", "none"],
                                     capture_output=True, text=True, env={"PATH": "/usr/bin", "ZDI_PROXY_DIR": str(proxy)},
                                     timeout=60)
                home.chmod(0o700)
                return got.stdout
        me = getpass.getuser()
        self.assertIn(f"is not {me}'s own directory of mode 0700", run(0o750, True, True))
        self.assertIn("is not inside", run(0o700, False, True))
        self.assertIn("is not inside", run(0o700, True, False))
        ok = run(0o700, True, True)
        self.assertNotIn("STOP: a run with the key", ok)
        self.assertNotIn("is not inside", ok)
        self.assertIn("no HEAD or no origin/main", ok)   # past the runner checks, at V4

    def test_a_dry_run_has_no_runner_check(self):
        with tempfile.TemporaryDirectory() as proxy:
            os.chmod(proxy, 0o700)
            got = start(proxy, "img", SHA, "run", "t-work", "none", "dry", "x")
        self.assertNotIn("runs as balistid-labrun", got.stdout)


class OneRunPerProxy(unittest.TestCase):
    def test_a_second_run_on_the_same_proxy_directory_is_refused(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            proxy = Path(tmp) / "proxy"
            proxy.mkdir(mode=0o700)
            with open(proxy / "run.lock", "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                got = start(proxy, "img", SHA, "run", "t-direct-2", "none")
            self.assertIn("another run uses", got.stdout)
            self.assertEqual(got.returncode, 2)


class Columns(unittest.TestCase):

    def test_an_unknown_column_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            os.chmod(outside, 0o700)
            for task, col in (("t-work", "landrun"), ("t-work", "none;id"), ("t-work", ""),
                              ("t-direct-2-codex", "cc"), ("t-direct-2-codex", "srt-real")):
                with self.subTest(task=task, col=col):
                    got = start(outside, "img", SHA, "run", task, col)
                    self.assertEqual(got.returncode, 2 if col else 1)
                    if col:
                        self.assertIn("STOP: the column of", got.stdout)
            self.assertNotIn("the column of", start(outside, "img", SHA, "run", "t-direct-2-codex", "landrun").stdout)

    def test_the_column_reaches_the_guest_and_the_ledger(self):
        text = SCRIPT.read_text()
        self.assertIn("zdicols=$COL", text)
        self.assertRegex(text, r"printf 'start(\\t%s){8}\\n'[^\n]*\"\$TASK\" \"\$COL\"")


class Pins(unittest.TestCase):
    def test_the_script_pins_this_directorys_configs(self):
        text = SCRIPT.read_text()
        pins = dict((name, sha) for sha, name in
                    re.findall(r"^\s*CONF_SHA=([0-9a-f]{64})\s+# this directory's (\S+)$", text, re.M))
        self.assertEqual(sorted(pins), ["nginx-openai.conf", "nginx.conf"])
        for name, sha in pins.items():
            self.assertEqual(sha, hashlib.sha256((HARNESS / name).read_bytes()).hexdigest(), name)
            self.assertRegex(text, rf"CONF={re.escape(name)} KEY=\S+ .*\n\s*CONF_SHA={sha}")

    def test_the_openai_config_forwards_one_path_and_sets_the_key_from_outside(self):
        conf = (HARNESS / "nginx-openai.conf").read_text()
        self.assertEqual(re.findall(r"^\s*location\s+((?:= )?\S+)\s*\{", conf, re.M), ["= /v1/responses", "/"])
        self.assertEqual(re.findall(r"^\s*proxy_pass\s+(\S+);", conf, re.M), ["https://api.openai.com/v1/responses"])
        self.assertRegex(conf, r"(?m)^\s*include openai-key\.conf;")
        self.assertRegex(conf, r"(?m)^\s*listen unix:run/zdi-proxy\.sock;")
        location = conf[conf.index("location = /v1/responses {"):conf.index("proxy_pass")]
        self.assertIn('if ($request_uri != "/v1/responses") { return 403; }', location)   # no query, no other spelling
        self.assertNotRegex(conf, r"Bearer sk-")

    def test_the_preflight_asks_for_the_model_the_guest_gives_codex(self):
        walls = REPO / "experiments" / "2026-11-29-sandbox-walls" / "harness"
        guest = re.findall(r"^\s*CODEX_MODEL=(\S+)$", (walls / "guest" / "launch.sh").read_text(), re.M)
        self.assertEqual(len(guest), 1)
        self.assertIn(f'{{"model":"{guest[0]}","input":"ok"', SCRIPT.read_text())
        self.assertIn(f"-m {guest[0]} ", (walls / "tools" / "mockapi" / "hosttest-codex.sh").read_text())

    def test_no_long_lived_child_inherits_a_lock(self):
        text = SCRIPT.read_text()
        self.assertEqual(text.count("7>&- 8>&-"), 3)   # the fake API, nginx and QEMU
        for line in ('"$R/mockapi" -listen', 'nginx -e "$P/logs/error.log" -p "$P/" -c "$P/$CONF" 2>>', '-serial "file:$R/serial.log"'):
            self.assertIn("7>&- 8>&-", next(l for l in text.splitlines() if line in l))

    def test_the_export_turns_zeros_into_holes_and_keeps_every_byte(self):
        text = SCRIPT.read_text()
        start = text.index('python3 -I -c "import os, sys\nfd = os.open(sys.argv[2]')
        code = text[start + len('python3 -I -c "'):text.index('" "$R/$f" "$RUN.$f"', start)]
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "out"
            out.mkdir()
            data = b"head" + bytes(5 << 20) + b"tail" + bytes(3 << 20)
            src.write_bytes(data)
            subprocess.run(["bash", "-c", 'exec 9<"$1"; python3 -I -c "$2" "$3" disk', "x", str(out), code, str(src)],
                           check=True, timeout=60)
            got = out / "disk"
            self.assertEqual(got.read_bytes(), data)
            self.assertLess(os.stat(got).st_blocks * 512, 3 << 20)   # 8 MiB of zeros take no blocks
            self.assertEqual(os.stat(got).st_mode & 0o777, 0o600)

    def test_a_failed_curl_is_a_failed_preflight_whatever_it_printed(self):
        text = SCRIPT.read_text()
        self.assertIn('"$URL$API") || code="curl exit $?"', text)
        self.assertNotIn('"$URL$API") || true', text)

    def test_a_run_end_prints_the_digest_of_its_two_ledger_lines(self):
        text = SCRIPT.read_text()
        body = text[text.index("ledger_end() {"):]
        body = body[:body.index("\n}\n")]
        self.assertLess(body.index('>> "$P/ledger.tsv"'), body.index("ledger sha256 %s"))
        self.assertIn("awk -F '\\t' -v r=\"$RUN\" '$3 == r' \"$P/ledger.tsv\" | sha256sum", body)

    def test_both_run_scripts_boot_only_the_snapshot_kernel(self):
        walls = REPO / "experiments" / "2026-11-29-sandbox-walls" / "harness" / "run_vm.sh"
        expected = (walls.parent / "repro" / "expected.sha256").read_text()
        want = re.search(r"^kernel ([0-9a-f]{64})$", expected, re.M).group(1)
        for script, boots in ((SCRIPT, '"$R/vmlinuz"'), (walls, '"$RUN.vmlinuz"')):
            with self.subTest(script=script.name):
                text = script.read_text()
                self.assertEqual(re.findall(r"^KERNEL_SHA=([0-9a-f]{64})$", text, re.M), [want])
                self.assertRegex(text, r"(?m)^KERNEL=(\$\{KERNEL:-)?/usr/lib/modules/7\.3\.6-arch1-1/vmlinuz\}?$")
                self.assertEqual(re.findall(r"-kernel (\S+)", text), [boots])
                checked = text.index(f"sha256sum < {boots}")
                self.assertLess(checked, text.index("qemu-system-x86_64"))
                # after the check the copy is only booted, never written again
                self.assertEqual(text[checked:].count(boots), 2)

    def test_the_config_forwards_one_path_and_sets_the_key_from_outside(self):
        conf = (HARNESS / "nginx.conf").read_text()
        self.assertEqual(re.findall(r"^\s*location\s+((?:= )?\S+)\s*\{", conf, re.M), ["= /v1/messages", "/"])
        self.assertEqual(re.findall(r"^\s*proxy_pass\s+(\S+);", conf, re.M), ["https://api.anthropic.com/v1/messages"])
        self.assertRegex(conf, r"(?m)^\s*include key\.conf;")
        self.assertNotRegex(conf, r"sk-ant-[a-z]+[0-9]*-")


if __name__ == "__main__":
    unittest.main()
