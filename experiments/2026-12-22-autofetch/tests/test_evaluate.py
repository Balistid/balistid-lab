# every case: an input where the old vyhodnot.py gives the wrong answer (asserted, so the test dies if the old script is
# ever changed) and evaluate.py the right one
import unittest
from fixture import *

CLAUDE_EXE = NPM + "/@anthropic-ai/claude-code/bin/claude.exe"
Z = 319918768


def base_run(root, cell):
    return mkrun(root, "base", cell=cell)


def row(r, path):
    return next(f for f in r["files"] if f["path"] == path)


class N1UseBelongsToContent(unittest.TestCase):
    pre = [(OLD, Z, "elf", CLAUDE_EXE)]
    new_ = [(NEW, Z, "elf", CLAUDE_EXE)]
    cell = "claude previous 600 2.1.352"
    installer = E(6, 3, "open", CLAUDE_EXE, argv0="npm install x")

    def case(self, ev, tmpd):
        run = mkrun(tmpd, "r", cell=self.cell, pre=self.pre, end=self.new_, idle=self.new_, ev=ev, restart_ver="2.1.352")
        return run, base_run(tmpd, self.cell)

    def test_old_version_executed_before_the_overwrite_is_not_use_of_the_new_one(self):
        ev = [E(-2, 1, "exec", CLAUDE_EXE, argv0="claude"), E(0.3, 2, "exec", CLAUDE_EXE, argv0="claude"), self.installer]
        with tmp() as d:
            run, base = self.case(ev, d)
            rc, out = old("vyhodnot.py", run, base)
            self.assertIn("downloaded F3", out)                      # the old script credits the new content with F3
            r = new(run, base); f = row(r, CLAUDE_EXE)
            self.assertEqual((f["cls"], f["maybe_cls"]), ("F0", None))

    def test_execution_after_the_installer_wrote_is_use_of_the_new_content(self):
        ev = [E(-2, 1, "exec", CLAUDE_EXE, argv0="claude"), self.installer, E(790, 4, "exec", CLAUDE_EXE, argv0="claude")]
        with tmp() as d:
            r = new(*self.case(ev, d)); f = row(r, CLAUDE_EXE)
            self.assertEqual(f["cls"], "F3")
            self.assertEqual(sorted(f["use"]["certain"]["F3"]), ["restart"])

    def test_without_write_evidence_the_old_execution_is_only_possible_use(self):
        ev = [E(-2, 1, "exec", CLAUDE_EXE, argv0="claude")]
        with tmp() as d:
            f = row(new(*self.case(ev, d)), CLAUDE_EXE)
            self.assertEqual((f["cls"], f["maybe_cls"]), ("F0", "F3"))

    def test_deleted_mapping_is_not_a_mapping_of_the_new_content(self):
        with tmp() as d:
            run, base = self.case([self.installer], d)
            (run / "out/o/maps.jsonl").write_text('{"t": %s, "pid": 9, "exe": "x", "argv": "x", "path": "%s", "deleted": true}\n' % (T + 500, CLAUDE_EXE))
            r = new(run, base)
            self.assertEqual(row(r, CLAUDE_EXE)["cls"], "F0")
            self.assertIn(CLAUDE_EXE, r["gone"])


class N2InvalidRunIsNotNone(unittest.TestCase):
    def test_fail_and_invalid_runs(self):
        with tmp() as d:
            run = mkrun(d, "f", cell="claude previous 600 2.1.352", fail="the claude process was in fewer than 3 samples", invalid="provenance differs")
            rc, out = old("vyhodnot.py", run)
            self.assertEqual(rc, 0); self.assertNotIn("INVALID", out)   # old: exit 0, reads like an empty result
            rc, out = new_cli(run)
            self.assertEqual(rc, 2); self.assertIn("INVALID", out); self.assertNotIn("no new code file", out)

    def test_unfinished_run_has_no_result(self):
        with tmp() as d:
            run = Path(d) / "u"; (run / "out").mkdir(parents=True)
            r = new(run)
            self.assertEqual(r["state"], "unfinished")

    def test_tool_not_alive_after_the_restart(self):
        files = [(NEW, 99, "elf", "/tmp/.bun-1000-lib.so")]
        with tmp() as d:
            run = mkrun(d, "dead", pre=[], end=files, rerun=0)
            rc, out = old("vyhodnot.py", run)
            self.assertIn("downloaded F0", out)                     # old: a clean-looking result
            rc, out = new_cli(run)
            self.assertEqual(rc, 2); self.assertIn("UNKNOWN", out)


class N3EmptyArgv(unittest.TestCase):
    def test_curl_with_empty_argv_is_listed_and_the_blind_spot_counted(self):
        ev = [E(20, 5, "exec", "/usr/bin/curl", exe="/usr/bin/curl", argv0="", argv=""), E(21, 6, "exec", "/usr/bin/true", exe="/usr/bin/true", argv0="", argv="true")]
        with tmp() as d:
            run = mkrun(d, "c", ev=ev)
            _, out = old("vyhodnot.py", run)
            self.assertNotIn("curl", out)
            r = new(run)
            self.assertEqual(r["n_exec"], 2); self.assertEqual(r["n_noargv"], 1)
            self.assertIn(("session", "/usr/bin/curl (argv empty)"), r["fetchy"])
            _, out = new_cli(run)
            self.assertIn("exec events: 2, of them without argv: 1", out)

    def test_empty_list_is_never_presented_as_evidence(self):
        with tmp() as d:
            run = mkrun(d, "e", ev=[E(20, 5, "exec", "/usr/bin/true", exe="/usr/bin/true", argv0="", argv="")])
            _, out = new_cli(run)
            self.assertIn("NOT evidence", out)

    def test_no_auto_update_flag_is_not_an_install(self):
        ev = [E(1, 5, "exec", "/usr/bin/node", argv="copilot --no-auto-update --version"), E(2, 6, "exec", "/usr/bin/node", argv="claude update")]
        with tmp() as d:
            run = mkrun(d, "n", ev=ev)
            _, out = old("vyhodnot.py", run)
            self.assertIn("--no-auto-update", out)
            self.assertEqual([a for _, a in new(run)["fetchy"]], ["claude update"])


class N5RunThenDeleted(unittest.TestCase):
    D = "/home/dev/.cache/x/installer"

    def test_code_in_no_manifest_is_reported(self):
        with tmp() as d:
            run = mkrun(d, "s", ev=[E(20, 7, "exec", self.D, exe=self.D, argv0="installer")], maps=[(21, self.D, False)])
            _, out = old("vyhodnot.py", run, base_run(d, "gemini previous 600 0.74.0"))
            self.assertNotIn(self.D, out)
            self.assertEqual(new(run)["gone"][self.D], {"F3": {"session"}, "F2": {"session"}})

    def test_file_present_only_in_the_idle_manifest_is_a_row_with_its_hash(self):
        with tmp() as d:
            run = mkrun(d, "s", idle=[(NEW, 9, "elf", self.D)], end=[], ev=[E(20, 7, "exec", self.D, exe=self.D, argv0="installer")])
            self.assertNotIn(self.D, old("vyhodnot.py", run)[1])
            f = row(new(run), self.D)
            self.assertEqual((f["cls"], f["gone"], f["sha"]), ("F3", True, NEW))


class N5ReadThenDeleted(unittest.TestCase):
    J = NPM + "/@google/gemini-cli/node_modules/nan/include_dirs.js"

    def test_code_read_by_an_installer_child_and_gone_at_the_end_is_listed(self):
        ev = [E(3, 10, "exec", "/usr/local/bin/node", argv0="npm install x", argv="npm install x"), E(9.9, 12, "read", self.J)]
        proc = [{"t": T + 8.8, "procs": [{"pid": 10, "ppid": 1, "args": ["npm install x"]}]}, {"t": T + 18.8, "procs": []}]
        with tmp() as d:
            run = mkrun(d, "g", ev=ev, proc=proc)
            self.assertNotIn("include_dirs", old("vyhodnot.py", run)[1])
            self.assertEqual(dict(new(run)["gone"][self.J]), {"F1i": {"session"}})


class N6InstallerChildRead(unittest.TestCase):
    J = NPM + "/@google/gemini-cli/node_modules/@github/keytar/script/install.js"

    def test_lifecycle_script_read_is_not_f1(self):
        ev = [E(3, 10, "exec", "/usr/local/bin/node", argv0="npm install x", argv="npm install x"), E(4, 10, "open", self.J, argv0="npm install x"),
              E(7.3, 11, "exec", "/usr/local/bin/node", exe="/usr/bin/bash", argv0=""),   # `sh -c node install.js`: no argv, argv0 node
              E(7.33, 11, "read", self.J)]
        proc = [{"t": T + 8.8, "procs": [{"pid": 10, "ppid": 1, "args": ["npm install x"]}]}]
        with tmp() as d:
            run = mkrun(d, "k", end=[(NEW, 535, "script", self.J)], ev=ev, proc=proc)
            base = base_run(d, "gemini previous 600 0.74.0")
            self.assertIn("downloaded F1", old("vyhodnot.py", run, base)[1])
            f = row(new(run, base), self.J)
            self.assertEqual((f["cls"], f["use"]["F1_installer"]), ("F0", 1))

    def test_the_tools_own_process_is_still_f1(self):
        ev = [E(1, 20, "exec", "/usr/local/bin/node", argv="node x"), E(2, 20, "read", self.J), E(3, 10, "exec", "/usr/local/bin/node", argv0="npm install x", argv="npm install x")]
        with tmp() as d:
            run = mkrun(d, "k", end=[(NEW, 535, "script", self.J)], ev=ev)
            self.assertEqual(row(new(run, base_run(d, "gemini previous 600 0.74.0")), self.J)["cls"], "F1")


class N7N8Connections(unittest.TestCase):
    CELL = "claude previous 600 2.1.352"

    def test_measurements_own_curl_in_the_second_of_done_is_post(self):
        net = [(934, {"name": "downloads.claude.ai", "outcome": "closed", "up": 900, "down": 5000})]
        with tmp() as d:
            run = mkrun(d, "p", cell=self.CELL, net=net)
            self.assertIn("restart  downloads.claude.ai", old("vyhodnot.py", run)[1].replace("   ", " "))
            self.assertIn(("post", "downloads.claude.ai"), new(run)["conns"])

    def test_refused_connections_are_not_counted_as_transfers(self):
        net = [(30, {"name": "downloads.claude.ai", "outcome": o}) for o in ("total cap reached", "denied address", "error TimeoutError")]
        with tmp() as d:
            run = mkrun(d, "q", cell=self.CELL, net=net)
            o = old("vyhodnot.py", run)[1]
            self.assertIn("downloads.claude.ai: 3", o); self.assertNotIn("cap reached", o)   # old: three ordinary connections
            n, ok_, up, down, bad = new(run)["conns"][("session", "downloads.claude.ai")]
            self.assertEqual((n, ok_, up, down), (3, 0, 0, 0)); self.assertEqual(sum(bad.values()), 3)
            self.assertIn("failed", new_cli(run)[1])


class N9Baseline(unittest.TestCase):
    L = "/tmp/.bun-1000-lib.so"
    CELL = "claude previous 600 2.1.352"

    def test_unusable_baseline_gives_unknown_origin_and_exit_3(self):
        with tmp() as d:
            run = mkrun(d, "r", cell=self.CELL, end=[(LIB, 99, "elf", self.L)], maps=[(5, self.L, False)])
            bad = mkrun(d, "bad", cell=self.CELL, fail="the claude process was in fewer than 3 samples", manifests=False)
            self.assertIn("downloaded F2", old("vyhodnot.py", run, bad)[1])
            rc, out = new_cli(run, bad)
            self.assertEqual(rc, 3); self.assertIn("NOT usable", out); self.assertIn("unknown", out)

    def test_run_given_as_its_own_baseline(self):
        with tmp() as d:
            run = mkrun(d, "r", cell=self.CELL, end=[(LIB, 99, "elf", self.L)])
            self.assertRegex(old("vyhodnot.py", run, run)[1], r"baseline\s+F0")
            r = new(run, run)
            self.assertFalse(r["baseline_ok"]); self.assertEqual(row(r, self.L)["origin"], "unknown")

    def test_baseline_of_another_cell_or_with_a_network(self):
        with tmp() as d:
            run = mkrun(d, "r", cell=self.CELL, end=[(LIB, 99, "elf", self.L)])
            other = mkrun(d, "o", cell="claude latest 600 2.1.353", end=[(LIB, 99, "elf", self.L)])
            self.assertFalse(new(run, other)["baseline_ok"])
            net = mkrun(d, "n", cell=self.CELL, end=[(LIB, 99, "elf", self.L)], net=[(5, {"name": "x", "outcome": "closed"})])
            self.assertFalse(new(run, net)["baseline_ok"])
            offline = mkrun(d, "ok", cell=self.CELL, end=[(LIB, 99, "elf", self.L)])
            self.assertEqual(row(new(run, offline), self.L)["origin"], "baseline")


class N4MovedLatest(unittest.TestCase):
    def test_latest_cell_whose_tag_moved_is_read_as_previous(self):
        import evaluate
        self.assertEqual(evaluate.effective_mode({"tool": "claude", "mode": "latest"}, {"latest": "2.1.354"})[0], "previous")
        self.assertEqual(evaluate.effective_mode({"tool": "claude", "mode": "latest"}, {"latest": "2.1.353"})[0], "latest")


if __name__ == "__main__":
    unittest.main()
