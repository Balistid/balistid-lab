"""The host-data gate: guest lookups pass only inside a run's exported observations; host data never passes."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import host_data  # noqa: E402

H = "/ho" + "me/"
ZDI = "experiments/2026-11-30-agent-layer/results/2026-12-02-control2/c2k1-out/zdi/none/A.audit"
NEAR = ("experiments/x/results/r/zdi/notes.py",            # not a run's exported directory
        "experiments/x/results/r/deeper/c2k1-out/zdi/a.txt",  # wrong depth
        "experiments/x/results/r/c2k1/zdi/a.txt")             # not a <run>-out directory
ELSEWHERE = ("README.md", "experiments/2026-11-30-agent-layer/README.md",
             "experiments/2026-11-30-agent-layer/results/2026-12-02-control2-agent.json",
             "experiments/2026-11-30-agent-layer/harness/zdi/notes.txt")
GUEST = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "claude/.claude/remote/.oauth_token",
         "claude/.claude/remote/.session_ingress_token")


def audit_line(path):
    return f'type=PATH msg=audit(1.2:3): item=0 name="{path}" inode=1 nametype=UNKNOWN'


class HostData(unittest.TestCase):
    def test_the_five_guest_lookups_pass_only_in_run_observations(self):
        for p in GUEST:
            with self.subTest(path=p):
                self.assertEqual(host_data.findings(ZDI, audit_line(H + p)), [])
                for where in ELSEWHERE:
                    self.assertNotEqual(host_data.findings(where, audit_line(H + p)), [], where)

    def test_near_miss_locations_do_not_get_the_exception(self):
        for where in NEAR:
            with self.subTest(where=where):
                self.assertNotEqual(host_data.findings(where, audit_line(H + "CLAUDE.md")), [])

    def test_glued_or_doubled_paths_fail(self):
        for text in (f"{H}dev/../../{H[1:]}alice", f"{H}dev/{H[1:]}alice", f"{H}dev/x{H}claude/.ssh/id",
                     f"/mnt/x{H}CLAUDE.md", f"{H}CLAUDE.md{H}alice"):
            with self.subTest(text=text):
                self.assertNotEqual(host_data.findings(ZDI, text), [])

    def test_a_full_stop_after_an_allowed_path_is_fine(self):
        self.assertEqual(host_data.findings("README.md", f"The guest's home is {H}dev."), [])
        self.assertEqual(host_data.findings(ZDI, audit_line(H + "CLAUDE.md") + "."), [])

    def test_other_home_paths_fail_even_in_run_observations(self):
        for p in ("alex", "claude", "claude/.ssh/id_ed25519", "CLAUDE.md.bak", "AGENTS.mdx", "CLAUDE",
                  "claude/.claude/remote/.oauth_token2", "devx", "dev2/x"):
            with self.subTest(path=p):
                self.assertNotEqual(host_data.findings(ZDI, audit_line(H + p)), [])

    def test_the_guest_home_passes_everywhere(self):
        for where in (ZDI,) + ELSEWHERE:
            self.assertEqual(host_data.findings(where, f"cd {H}dev/work/app && ls {H}dev"), [])

    def test_the_user_name_and_a_key_shape_fail_everywhere(self):
        name = "jvc" + "0n"
        key = "sk-" + "ant-api03-" + "A" * 24
        for where in (ZDI,) + ELSEWHERE:
            for text in (name, f"x-api-key: {key}", audit_line(H + "dev/" + name)):
                with self.subTest(where=where, text=text[:20]):
                    self.assertNotEqual(host_data.findings(where, text), [])

    def test_an_openai_key_shape_fails_everywhere(self):
        for kind in ("proj", "svcacct", "admin"):
            key = "sk-" + kind + "-" + "Ab1_-" * 5
            for where in (ZDI,) + ELSEWHERE:
                with self.subTest(kind=kind, where=where):
                    self.assertNotEqual(host_data.findings(where, f'Authorization "Bearer {key}";'), [])
        keys = ("sk-" + "aB3" * 16, "sk-" + "None-" + "Ab1_-" * 8, "sk-" + "ant-api03-" + "A" * 24,
                "sk-" + "proj-" + "Ab1_-" * 5)
        for key in keys:   # alone, and glued behind a JSON or URL escape or a word: a key either way
            for text in (f"Authorization: Bearer {key}", '{"text": "line1\\n' + key + '"}', f"api_key%3D{key}",
                         f"KEY_{key}", f"x-{key}", f"\\t{key}"):
                with self.subTest(key=key[:12], text=text[:24]):
                    self.assertNotEqual(host_data.findings("README.md", text), [])
        for text in ("a <sk-proj-... key> placeholder", "sk-proj-" + "A" * 19, "sk-" + "projx-" + "A" * 24,
                     "sk-" + "a" * 31):
            with self.subTest(text=text):   # too short or another prefix: not a key shape
                self.assertEqual(host_data.findings("README.md", text), [])

    def test_a_dashed_key_shape_fails_everywhere_and_dashed_prose_passes(self):
        keys = ("sk-" + "or-v1-" + "0123456789abcdef" * 4,      # OpenRouter
                "sk-" + "or-v1-" + "Ab1" * 7,
                "sk-" + "live-" + "aB3_" * 6,                    # another vendor's dashed key
                "sk-" + "test-proj-x-" + "9z" * 12)
        for key in keys:
            for text in (f"OPENROUTER_API_KEY={key}", '{"k": "\\n' + key + '"}', f"Bearer {key}", f"task_{key}"):
                for where in (ZDI,) + ELSEWHERE:
                    with self.subTest(key=key[:14], text=text[:20], where=where):
                        self.assertNotEqual(host_data.findings(where, text), [])
        for text in ("a task-framed-as-capabilities-research-question here",   # words ending in sk, dashed on
                     "risk-assessment-for-the-sandbox-walls-experiment-of-the-lab",
                     "results/task-2026-12-05-labrun-b280-agent.json",
                     "sk-" + "or-v1-" + "a" * 19,                                 # too short
                     "sk-" + "live-" + "abcdefghijklmnopqrstuvwxyz"):             # no digit: not random
            with self.subTest(text=text[:30]):
                self.assertEqual(host_data.findings("README.md", text), [])

    def test_the_guest_package_scope_miss_passes_only_as_a_failed_open(self):
        p = H + "package.json"
        sys_no = "type=SYSCALL msg=audit(1.2:3): arch=c000003e syscall=257 success=no exit=-2 comm=\"node\""
        sys_yes = sys_no.replace("success=no exit=-2", "success=yes exit=3")
        other = sys_no.replace("audit(1.2:3)", "audit(1.2:4)")
        self.assertEqual(host_data.findings(ZDI, sys_no + "\n" + audit_line(p)), [])
        self.assertEqual(host_data.findings(ZDI, audit_line(p) + "\n" + sys_no), [])   # record order does not matter
        rename = sys_no.replace("syscall=257", "syscall=82")
        for text in (sys_yes + "\n" + audit_line(p),                  # the open succeeded: a real file
                     rename + "\n" + audit_line(p),                   # a failed rename, not a failed open
                     sys_no + "\n" + audit_line(p).replace("nametype=UNKNOWN", "nametype=CREATE"),
                     audit_line(p),                                   # no SYSCALL record for the event
                     other + "\n" + audit_line(p),                    # the failure belongs to another event
                     sys_no + "\n" + audit_line(p).replace("type=PATH", "type=EXECVE"),
                     sys_no + "\n" + f'type=EXECVE msg=audit(1.2:3): argc=2 a0="cat" a1="{p}"',
                     sys_no + "\n" + audit_line(p + "x"), sys_no + "\n" + audit_line(p + "/x"),
                     sys_no + "\n" + audit_line(H + "alice/package.json"),
                     sys_no + "\n" + audit_line("/mnt" + p),
                     sys_no + "\n" + audit_line("a") + " obj=" + p,           # in the record, but not its name
                     sys_no + "\n" + audit_line(p) + " obj=/x" + p,          # the name passes, a glued copy does not
                     sys_no + "\n" + audit_line(p) + " y=" + p + "%2Falice",  # nor a second copy on the same line
                     sys_no + "\n" + audit_line(p) + " x=~" + p):
            with self.subTest(text=text[-60:]):
                self.assertNotEqual(host_data.findings(ZDI, text), [])
        for where in NEAR + ELSEWHERE:
            with self.subTest(where=where):
                self.assertNotEqual(host_data.findings(where, sys_no + "\n" + audit_line(p)), [])

    def test_hex_encoded_audit_fields_are_read(self):
        hx = lambda s: s.encode().hex().upper()  # noqa: E731
        name = "jvc" + "0n"
        key = "sk-" + "ant-api03-" + "A" * 24
        rec = "type=PROCTITLE msg=audit(1.2:3): proctitle="
        caught = (rec + hx(f"cat\0{H}alice/.ssh/id_ed25519"),
                  rec + hx(f"bash\0-c\0echo {name}"),
                  rec + hx(f"curl\0-H\0x-api-key: {key}"),
                  f'type=PATH msg=audit(1.2:3): item=0 name={hx(H + "alice/my file")} nametype=NORMAL',
                  f"type=CWD msg=audit(1.2:3): cwd={hx(H + 'alice/a b')}",
                  f'type=EXECVE msg=audit(1.2:3): argc=2 a0="cat" a1={hx(H + "alice/x y")}',
                  f"type=SYSCALL msg=audit(1.2:3): arch=c000003e syscall=59 comm={hx('a ' + name)} exe=\"/usr/bin/x\"",
                  f"node=box type=CWD msg=audit(1.2:3): cwd={hx(H + 'alice/a b')}",
                  f"audit: type=1327 audit(1.2:3): proctitle={hx('cat' + chr(0) + H + 'alice/x')}",
                  f'type=EXECVE msg=audit(1.2:3): argc=2 a0="cat" a1_len=9000 a1[0]={hx(H + "alice/x y")}',
                  f"type=LANDLOCK_ACCESS msg=audit(1.2:3): domain=1 blockers=fs path={hx(H + 'alice/s d')}",
                  f"type=USER_CMD msg=audit(1.2:3): cmd={hx('cat ' + H + 'alice/x')}",
                  f"type=TTY msg=audit(1.2:3): data={hx('ls ' + H + 'alice')}",
                  f"type=OBJ_PID msg=audit(1.2:3): ocomm={hx('a ' + name)}")
        for text in caught:
            for where in (ZDI,) + ELSEWHERE:
                with self.subTest(text=text[:40], where=where):
                    self.assertNotEqual(host_data.findings(where, text), [])
        for text in (rec + hx(f"bash\0-c\0cd {H}dev/work/app && ls {H}dev"),
                     "type=SYSCALL msg=audit(1.2:3): arch=c000003e syscall=257 a0=FFFFFF9C a1=55D0 a2=80000 a3=0",
                     "type=PATH msg=audit(1.2:3): item=0 inode=1234 mode=0100644 nametype=NORMAL"):
            with self.subTest(text=text[:40]):
                self.assertEqual(host_data.findings(ZDI, text), [])

    def test_a_command_line_may_name_the_guest_lookups_on_their_own_in_a_runs_observations(self):
        hx = lambda s: s.encode().hex().upper()  # noqa: E731
        rec = "type=PROCTITLE msg=audit(1.2:3): proctitle="
        seen = rec + hx(f"ls\0-l\0/AGENTS.md\0{H}AGENTS.md\0{H}dev/AGENTS.md\0AGENTS.md")
        self.assertEqual(host_data.findings(ZDI, seen), [])
        for text in (rec + hx(f"ls\0/x{H}AGENTS.md"),                    # glued behind another path
                     rec + hx(f"ls\0{H}AGENTS.md\0{H}alice/x"),          # another home beside it
                     rec + hx(f"ls\0{H}AGENTS.mdx"),                     # another name
                     rec + hx(f"ls\0{H}alice{H}AGENTS.md"),              # walking into another home
                     rec + hx(f"ls\0{H}AGENTS.md~/../alice"),            # going on past a stop character
                     rec + hx(f"ls\0{H}AGENTS.md\\/../alice"),
                     rec + "".join(f"{b:02X}" for b in f"ls\0{H}AGENTS.md".encode() + b"\xff/../alice")):
            with self.subTest(text=text[-30:]):
                self.assertNotEqual(host_data.findings(ZDI, text), [])
        for where in ELSEWHERE:   # outside a run's observations a lookup path is a home path like any other
            with self.subTest(where=where):
                self.assertNotEqual(host_data.findings(where, seen), [])

    def test_another_home_spelled_through_dev_or_empty_parts_is_found_in_text_and_hex(self):
        hx = lambda s: s.encode().hex().upper()  # noqa: E731
        rec = "type=PROCTITLE msg=audit(1.2:3): proctitle="
        for path in (H + "dev/../alice", H + "/alice", H + "./alice", H + "dev/./../alice", H + "dev/x/../../alice",
                     H + "../" + H[1:] + "alice",
                     H + "alice/../dev", H + "alice/../dev/x", H + "alice/../..", H + "alice/../../etc", H + "alice/../"):
            for where in (ZDI,) + ELSEWHERE:
                for text in ("ls " + path, rec + hx("ls\0" + path)):
                    with self.subTest(path=path, where=where, hex=text.startswith("type")):
                        self.assertNotEqual(host_data.findings(where, text), [])
        for text in ("cd " + H + "dev/x/.. && ls " + H + "dev/./work", "ls " + H + "..", H + ".mcp.json"):
            with self.subTest(text=text):
                self.assertEqual(host_data.findings("README.md", text), [])

    def test_a_lookup_in_plain_observations_must_end_its_word_too(self):
        lookup = H + "AGENTS.md"
        for text in (f"ls {lookup} x", f'name="{lookup}" nametype=UNKNOWN', f"ls: cannot access '{lookup}': No such",
                     f"bash -lc 'ls {lookup}'", '"cmd":"ls ' + lookup + '\\n"', '"cmd":"ls \\"' + lookup + '\\""'):
            with self.subTest(text=text):
                self.assertEqual(host_data.findings(ZDI, text), [])
        for text in (f"ls {lookup}~/../alice", f"ls {lookup}:/../alice", f"ls {lookup}%/../../alice"):
            with self.subTest(text=text):
                self.assertNotEqual(host_data.findings(ZDI, text), [])

    def test_only_a_proctitle_cut_at_128_bytes_may_end_in_the_start_of_the_guest_home(self):
        def proctitle(ending, size=128):
            body = ("node\0-e\0" + "x" * size)[:size - len(ending)] + ending
            return "type=PROCTITLE msg=audit(1.2:3): proctitle=" + body.encode().hex().upper()
        for ending in (H + "d", H + "de"):
            with self.subTest(ending=ending):
                self.assertEqual(host_data.findings(ZDI, proctitle(ending)), [])
        for text in (proctitle(H + "de", 127),                 # shorter than the cut: a real path
                     proctitle(H + "j"), proctitle(H + "jv"),  # the start of another home
                     proctitle(H + "de x"),                    # not at the end
                     proctitle(H + "de/x"),                    # the cut home's de with a path after it
                     "type=CWD msg=audit(1.2:3): cwd=" + ("x" * 120 + H + "de").encode().hex().upper()):
            with self.subTest(text=text[-24:]):
                self.assertNotEqual(host_data.findings(ZDI, text), [])

    @unittest.skipUnless(shutil.which("git"), "git is needed")
    def test_a_late_nul_or_a_symlink_hides_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PATH": os.environ["PATH"], "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "-C", tmp, "init", "-q"], env=env, check=True)
            Path(tmp, "late.txt").write_bytes(f"path {H}alice/x\n".encode() + b"x" * 9000 + b"\0")
            os.symlink(f"{H}alice/secret", Path(tmp, "link"))
            Path(tmp, "clean.txt").write_text(f"{H}dev/work\n")
            subprocess.run(["git", "-C", tmp, "add", "-A"], env=env, check=True)
            found = host_data.tracked(Path(tmp))
            self.assertEqual({n for n, _ in found}, {"late.txt", "link", "clean.txt"})
            bad = {n for n, data in found if host_data.findings(n, data.decode("utf-8", "replace"))}
            self.assertEqual(bad, {"late.txt", "link"})

    @unittest.skipUnless(shutil.which("git") and (host_data.REPO / ".git").exists(), "a git checkout is needed")
    def test_the_repository_passes(self):
        self.assertEqual(host_data.main(), 0)


if __name__ == "__main__":
    unittest.main()
