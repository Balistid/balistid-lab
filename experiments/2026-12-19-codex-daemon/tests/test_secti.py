"""A made-up run in the guest's and the proxy's formats, scored by secti.py; the expected results are worked out by hand.
  python3 -I -m unittest discover -s experiments/2026-12-19-codex-daemon/tests"""
import io
import json
from contextlib import redirect_stdout
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))
import secti  # noqa: E402

S_END, STOP = 1000, 1000 + 6 * 3600


def run_dir(d, cpu_per_sample=1, rss=90_000_000, after_stop=True, names=("chatgpt.com",)):
    o = d / "out" / "o"
    (o / "inv").mkdir(parents=True)
    (o / "session-end.txt").write_text(f"{S_END}\n")
    (o / "stop-at.txt").write_text(f"{STOP}\n")
    daemon = {"pid": 50, "ppid": 1, "start": 7, "args": ["/home/dev/.codex/packages/app-server-daemon/releases/0.179.0/bin/codex", "app-server", "--listen", "unix://"]}
    upd = {"pid": 51, "ppid": 1, "start": 8, "cpu": 0, "rss": 5_000_000,
           "args": ["/home/dev/.codex/x/codex", "app-server", "daemon", "pid-update-loop"]}
    lines = []
    for i, t in enumerate(range(900, STOP + 600, 10)):
        procs = [] if t < 950 else [dict(daemon, cpu=i * cpu_per_sample, rss=rss)]
        if t >= 950 and (t < STOP or after_stop):
            procs.append(upd)
        if t >= STOP:
            procs = [p for p in procs if p["pid"] != 50]
        lines.append(json.dumps({"t": t, "procs": procs, "ss": []}))
    (o / "proc.jsonl").write_text("\n".join(lines) + "\n")
    # first connection 5 min after the daemon's first sample (950), then hourly
    net = [{"t": 950 + 300 + k * 3600, "name": n, "addr": "8.8.8.8", "up": 1000, "down": 20_000, "outcome": "closed"}
           for k in range(5) for n in names]
    (d / "net.jsonl").write_text("\n".join(json.dumps(r) for r in net) + "\n")
    rel = "/home/dev/.codex/packages/app-server-daemon/releases/0.179.0/codex"
    (o / "inv" / f"{STOP - 100}.tsv").write_text(f"374000000\t{rel}\n")
    return d


class T(unittest.TestCase):
    def score(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            return secti.score(run_dir(Path(d), **kw))

    def test_as_predicted(self):
        rows, worth, down, _ = self.score(names=("chatgpt.com", "api.openai.com"))
        res = [r[2] for r in rows]
        # CPU: 1 tick per 10 s = 0.1 % of one core; RSS 90 MB; updater survives the stop, which is a trigger
        self.assertEqual(res, ["as predicted", "as predicted", "as predicted", "not testable", "as predicted",
                               "as predicted"], rows)
        self.assertIn("0.10 %", rows[4][1])
        self.assertEqual(len(worth), 1)
        self.assertTrue(worth[0].startswith("`daemon stop` leaves running"))
        self.assertEqual(down, 10 * 20_000)

    def test_triggers(self):
        rows, worth, _, _ = self.score(cpu_per_sample=30, after_stop=False, names=("telemetry.example.net",))
        res = [r[2] for r in rows]
        self.assertEqual(res[2], "not as predicted")    # one name, outside the groups
        self.assertEqual(res[4], "not as predicted")    # 30 ticks per 10 s = 3 %
        self.assertEqual(res[5], "not as predicted")    # nothing left after the stop
        self.assertEqual(len(worth), 2, worth)          # outside host, CPU over 2 %

    def test_empty_data_is_an_error(self):
        """a guest FAIL, no daemon in the samples, or an empty proxy log ends with an error, not a table"""
        for spoil in ("fail", "no daemon", "no net"):
            with tempfile.TemporaryDirectory() as d:
                r = run_dir(Path(d))
                o = r / "out" / "o"
                if spoil == "fail":
                    (o / "FAIL.txt").write_text("no managed-daemon process\n")
                elif spoil == "no daemon":
                    lines = [json.loads(x) for x in (o / "proc.jsonl").read_text().splitlines()]
                    for x in lines:
                        x["procs"] = [p for p in x["procs"] if not secti.is_daemon(p)]
                    (o / "proc.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
                else:
                    (r / "net.jsonl").write_text("")
                with self.assertRaises(SystemExit, msg=spoil):
                    secti.score(r)


class Stored(unittest.TestCase):
    def test_the_stored_runs_give_the_stored_tables(self):
        """secti.py on each stored run prints exactly results/<run>-secti.md"""
        e = Path(__file__).resolve().parent.parent
        for run in ("cdw-test1", "cdw-run1"):
            out = io.StringIO()
            with redirect_stdout(out):
                sys.argv = ["secti.py", str(e / "results" / run)]
                secti.main()
            self.assertEqual(out.getvalue(), (e / "results" / f"{run}-secti.md").read_text(), run)


if __name__ == "__main__":
    unittest.main()
