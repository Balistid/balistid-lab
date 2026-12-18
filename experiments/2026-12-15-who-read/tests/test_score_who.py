"""score_who.py on made-up chains with known answers, and on a stored run changed in one place."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

E = Path(__file__).resolve().parents[1]
DATA = E / "results/2026-12-15-who-read"
spec = importlib.util.spec_from_file_location("score_who", E / "harness/score_who.py")
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)


def rec(n, call, pid, ppid, exe, up=None, by=None, decoy=False):
    """one slim record; up: the event id its PPID names, by: (exe, pid, event id or None) of SPAWNED_BY"""
    sc = {"SYSCALL": call, "pid": pid, "ppid": ppid, "exe": f"/usr/bin/{exe}", "PPID": {"EVENT_ID": up} if up else {"START_TIME": 1}}
    if by:
        sc["SPAWNED_BY"] = {"exe": f"/usr/bin/{by[0]}", "pid": by[1], **({"EVENT_ID": by[2]} if by[2] else {"START_TIME": 1})}
    return {"at": n * 100, "len": 100, "ID": f"{n}.000:{n}", "decoy": decoy, "SYSCALL": sc}


WHOLE = [rec(1, "execve", 10, 1, "lab-agent"), rec(5, "execve", 20, 10, "bash", "1.000:1", ("lab-agent", 20, "1.000:1")),
         rec(6, "execve", 21, 20, "cat", "5.000:5", ("bash", 21, "5.000:5")), rec(7, "openat", 21, 20, "cat", "5.000:5", ("bash", 20, "5.000:5"), True)]
# pid 30 was made by fork alone: no record, Laurel found its program in /proc
GAP = [rec(1, "execve", 10, 1, "lab-agent"), rec(4, "execve", 29, 10, "bwrap", "1.000:1", ("lab-agent", 29, "1.000:1")),
       rec(5, "execve", 31, 30, "bash", None, ("bwrap", 30, None)), rec(6, "openat", 32, 31, "cat", "5.000:5", ("bash", 31, "5.000:5"), True)]


class Chains(unittest.TestCase):
    def run_on(self, records):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
            (Path(t) / "windows-agent.txt").write_text("plain-rule 0 2.0 3.0 0\nplain-rule 1 4.5 9.0 0\n")
            return sw.chains(Path(t))["plain-rule"]

    def test_a_whole_chain_names_the_top(self):
        s = self.run_on(WHOLE)
        self.assertEqual((s["reads"], s["records"], s["top by links"], s["bytes back, max"]), (1, 1, 1, 600))

    def test_the_top_is_named_by_its_child_when_its_own_record_is_gone(self):
        self.assertEqual(self.run_on(WHOLE)["top by links, its own record hidden"], 1)

    def test_a_process_made_by_fork_alone_ends_the_way(self):
        s = self.run_on(GAP)
        self.assertEqual((s["top by links"], s["top by pid"], s["the way ends at"], s["last named"]), (0, 0, {"START_TIME": 1}, {"bwrap START_TIME": 1}))

    def test_the_pid_helps_when_only_the_link_is_missing(self):
        cut = json.loads(json.dumps(WHOLE))
        for r in cut[1:]:
            r["SYSCALL"]["PPID"] = {"START_TIME": 1}
            r["SYSCALL"].pop("SPAWNED_BY")
        s = self.run_on(cut)
        self.assertEqual((s["top by links"], s["top by pid"]), (0, 1))

    def test_a_read_without_a_record_is_not_counted_as_named(self):
        s = self.run_on(WHOLE[:-1])
        self.assertEqual((s["records"], s["no record"], s.get("top by links", 0)), (0, 1, 0))


class Readers(unittest.TestCase):
    def changed(self, name, edit, run="who1"):
        d = Path(tempfile.mkdtemp()) / run
        self.addCleanup(shutil.rmtree, d.parent)
        shutil.copytree(DATA / run, d)
        (d / name).write_text(edit((d / name).read_text()))
        return sw.readers(d)

    def test_the_parent_of_another_pid_is_not_the_direct_parent(self):
        s = self.changed("laurel-masked.jsonl", lambda t: t.replace('"exe":"/usr/bin/bash"}', '"exe":"/usr/bin/zsh"}'))
        self.assertEqual((s["groups"]["svc-child"]["direct_parent"], s["groups"]["svc-child"]["reader"]), (0, 20))

    def test_a_missing_record_lowers_the_count(self):
        def drop(t):
            rows = t.splitlines()
            rows.remove(next(r for r in rows if '"SYSCALL":"openat"' in r))
            return "\n".join(rows) + "\n"
        self.assertEqual(self.changed("laurel-masked.jsonl", drop)["groups"]["svc-main"]["records"], 19)

    def test_a_record_while_nobody_reads_is_reported(self):
        def shift(t):  # the control window now covers the first read
            rows = [r.split() for r in t.splitlines()]
            rows[0][3] = rows[1][3]
            return "\n".join(" ".join(r) for r in rows) + "\n"
        self.assertEqual(self.changed("windows.txt", shift)["records_outside_reads"], 1)

    def test_a_stray_record_is_not_hidden_by_the_agents_reads(self):
        self.assertEqual(self.changed("windows.txt", str, "who4")["records_outside_reads"], 0)
        gone = self.changed("windows-agent.txt", lambda t: "\n".join(t.splitlines()[:-1]) + "\n", "who4")
        self.assertEqual(gone["records_outside_reads"], 1)

    def test_a_missing_kind_of_reader_is_an_error(self):
        with self.assertRaises(ValueError):
            self.changed("windows.txt", lambda t: "\n".join(r for r in t.splitlines() if "kept-reader" not in r))


class Stored(unittest.TestCase):
    def recompute(self, edit):
        """tools/recompute.py on a copy of the experiment, after edit(experiment's copy)"""
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t)
        shutil.copytree(E, t / E.name, ignore=shutil.ignore_patterns("__pycache__"))
        edit(t / E.name)
        return subprocess.run([sys.executable, E.parents[1] / "tools/recompute.py", t / E.name / "results/2026-12-15-who-read-who.json"],
                              capture_output=True, text=True).returncode

    def test_the_stored_result_matches_and_a_change_does_not(self):
        def one_more_unknown(e):
            f = e / "results/2026-12-15-who-read-who.json"
            f.write_text(f.read_text().replace('"parent_unknown": 17', '"parent_unknown": 18'))

        def another_record(e):
            f = e / "results/2026-12-15-who-read/who3/records.jsonl"
            f.write_text(f.read_text().replace("/claude", "/other"))
        self.assertEqual([self.recompute(x) for x in (lambda e: None, one_more_unknown, another_record)], [0, 1, 1])

    def test_a_run_left_out_or_an_extra_key_does_not_pass(self):
        """every prediction has its run and its data directory, and the file holds no key the checker does not know"""
        def drop_who4(e, also_data=False):
            f = e / "results/2026-12-15-who-read-who.json"
            d = json.loads(f.read_text())
            d["runs"].remove("who4")
            del d["scores"]["who4"]
            d["n"] = 3
            if also_data:
                d["stored_sha256"] = {k: v for k, v in d["stored_sha256"].items() if not k.startswith("who4/")}
                shutil.rmtree(e / "results/2026-12-15-who-read/who4")
            f.write_text(json.dumps(d, indent=1))

        def extra_key(e):
            f = e / "results/2026-12-15-who-read-who.json"
            d = json.loads(f.read_text())
            d["note"] = "anything"
            f.write_text(json.dumps(d, indent=1))
        self.assertEqual([self.recompute(x) for x in (drop_who4, lambda e: drop_who4(e, True), extra_key)], [1, 1, 1])

    def test_no_path_of_a_home_is_stored(self):
        for f in DATA.glob("*/*"):
            self.assertNotIn("/home/", f.read_text(), f.name)


if __name__ == "__main__":
    unittest.main()
