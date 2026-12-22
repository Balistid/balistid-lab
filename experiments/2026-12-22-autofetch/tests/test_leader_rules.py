# ZMENY.md 22 Dec 00:13, rules 1 to 8 and the timeline
import unittest
from fixture import *
import evaluate, table

J = "/home/dev/.npm-global/lib/node_modules/@google/gemini-cli/bundle/gemini.js"
SCREEN = "\x1b[1m│ Gemini CLI update available! 0.74.0 → 0.74.1  │\x1b[0m\r\nUpdate successful! The new version will be used on your next run.\n"


class Rules(unittest.TestCase):
    def test_5_only_home_and_tmp_count_the_rest_is_listed_apart(self):
        with tmp() as d:
            run = mkrun(d, "r", end=[(NEW, 99, "elf", "/var/tmp/x.so"), (LIB, 99, "elf", "/tmp/y.so"), (OLD, 99, "elf", "/dev/shm/z")])
            r = new(run)
            self.assertEqual([f["path"] for f in r["files"]], ["/tmp/y.so"])
            self.assertEqual(sorted(f["path"] for f in r["outside"]), ["/dev/shm/z", "/var/tmp/x.so"])
            self.assertIn("listed apart", new_cli(run)[1])

    def test_6_codex_plugin_folder_is_the_one_seen_in_rows_24_and_27(self):
        self.assertEqual(evaluate.CODEX_PLUGINS, "/home/dev/.codex/.tmp/plugins")

    def test_7_network_bytes_per_phase_or_not_available(self):
        net = [(30, {"name": "a", "outcome": "closed", "up": 5, "down": 2_000_000}), (790, {"name": "a", "outcome": "closed", "up": 1, "down": 7}),
               (31, {"name": "a", "outcome": "denied address"})]
        with tmp() as d:
            r = new(mkrun(d, "n", net=net))
            self.assertEqual(r["net"]["session"], [1, 5, 2_000_000]); self.assertEqual(r["net"]["restart"], [1, 1, 7])
            self.assertEqual(r["big_conns"], [(30.0, "a", 2_000_000)])
            r = new(mkrun(d, "m"))
            self.assertIsNone(r["net"]); self.assertIn("not available", new_cli(Path(d) / "m")[1])

    def test_8_watched_time(self):
        with tmp() as d:
            self.assertEqual(new(mkrun(d, "w"))["watch"], {"session": 180, "idle": 540, "restart session": 120, "run": 934})

    def test_timeline_and_screen_text(self):
        ev = [E(3.5, 10, "exec", "/usr/local/bin/node", argv0="npm", argv="npm install -g x@0.74.1"), E(6.7, 10, "open", J, argv0="npm install x"),
              E(790, 11, "exec", J, exe="/usr/bin/env", argv0="")]
        with tmp() as d:
            run = mkrun(d, "t", pre=[(OLD, 6068, "script", J)], idle=[(NEW, 6068, "script", J)], end=[(NEW, 6068, "script", J)], ev=ev,
                        restart_ver="0.74.1", extra={"session.txt": SCREEN, "rerun.txt": "nothing here\n"})
            r = new(run, mkrun(d, "b", cell="gemini previous 600 0.74.0"))
            tl = "\n".join(evaluate.timeline(r))
            self.assertIn("first exec naming an install or fetch: +3.5 s", tl)
            self.assertIn("an installer opened it first at +6.7 s", tl)
            self.assertIn("new version first used at the restart: +790.0 s", tl)
            self.assertEqual(r["screen"]["session"][1], ["│ Gemini CLI update available! 0.74.0 → 0.74.1  │", "Update successful! The new version will be used on your next run."])
            self.assertEqual(r["screen"]["rerun"][1], [])


class Prediction11InTwoParts(unittest.TestCase):
    def test_gemini_new_file_ran_but_not_only_as_f1(self):
        def f(path, cls): return {"origin": "downloaded", "path": path, "kind": "script", "size": 10, "cls": cls, "use": {"certain": {cls: {"restart"}}}}
        g = {"state": "ok", "reasons": [], "cell": {"version": "0.74.0"}, "versions": {"restart": "0.74.1"},
             "files": [f("/a/gemini.js", "F3"), f("/a/other.js", "F1")], "fetchy": [], "tags": None, "mode": "previous", "bytes": {}, "dir": "/nonexistent"}
        R = {c: None for c in table.CELLS}; R["gemini:previous"] = g
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()) as out: table.preds(R, None)
        o = out.getvalue()
        self.assertRegex(o, r"P11a.*came true"); self.assertRegex(o, r"P11b.*did not")


if __name__ == "__main__":
    unittest.main()
