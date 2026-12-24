"""README.md against its data: python3 -I -m unittest discover -s experiments/2026-12-24-git-3/tests"""
import copy
import importlib.util
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("replay_table", HERE / "replay/table.py")
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)
README, DATA, RUNS = (HERE / "README.md").read_text(), table.cells(), table.whole()


class Replay(unittest.TestCase):
    def test_the_table_the_counts_and_the_chart_come_from_the_data(self):
        self.assertEqual(README.split(table.MARKS[0])[1].split(table.MARKS[1])[0], table.table(DATA))
        text = " ".join(README.split())
        self.assertEqual([s for s in table.sentences(DATA) if s not in text], [])
        self.assertEqual((HERE / "results/whole-tools.svg").read_text(), table.chart(RUNS))

    def test_every_sequence_belongs_to_one_project_and_ran_in_every_arm(self):
        names = [s["name"] for p in table.PROJECTS for s in p["sequences"]]
        script = re.search(r'ALL="([^"]+)"', (HERE / "replay/replay.sh").read_text())[1].split()
        self.assertEqual(sorted(names), sorted(script))
        for name in names:
            self.assertEqual(DATA[name, "today"][0], "WORKS", name)   # the copy itself is right
            self.assertTrue({(name, a) for a in ("plain", "env", "config")} <= set(DATA), name)

    def test_the_raw_output_says_the_same(self):
        seen = {}
        for part in re.split(r"(?m)^(?=# \S+, arm )", (HERE / "results/replay-raw.txt").read_text())[1:]:
            name, arm, target = re.match(r"# (\S+), arm (\S+), target (\w+),", part).groups()
            seen[name, arm, target] = "WORKS" if re.search(r"(?m)^rc=0$", part) and re.search(r"(?m)^commit$", part) else "FAILS"
        kept = {tuple(x.split("\t")[:3]): x.split("\t")[3] for x in (HERE / "results/replay.tsv").read_text().splitlines()[1:]}
        self.assertEqual(seen, kept)

    def test_one_changed_run_changes_the_page(self):
        for name, arm in DATA:
            if arm in ("plain", "env", "config") and DATA[name, "plain"][0] == "FAILS":
                data = copy.deepcopy(DATA)
                data[name, arm] = ("WORKS" if DATA[name, arm][0] == "FAILS" else "FAILS", "x")
                self.assertNotEqual(table.table(data), table.table(DATA), (name, arm))

    def test_what_the_text_says_of_the_whole_tools(self):
        good = {("actions/checkout", a) for a in ("control", "config-fixed", "leftover")} | {("Jenkins", a) for a in ("unchanged", "new-default-variable-sha1", "new-default-config-sha1")} | {(t, a) for t in ("BuildKit", "Dagger") for a in ("unchanged", "sha1-inside-the-wrapper")}
        self.assertEqual({k for k, ok in RUNS.items() if ok}, good)
        self.assertEqual(len(RUNS), 27)

    def test_the_second_replay_agrees(self):
        again = [x.split("\t") for x in (HERE / "results/replay-again.tsv").read_text().splitlines()[1:]]
        self.assertEqual((len(again), len({r[0] for r in again})), (32, 6))
        self.assertEqual([r for r in again if DATA[r[0], r[1]][0] != r[3]], [])

    def test_npm_and_pnpm(self):
        seen = {}
        for run in (HERE / "results/git-dependencies.txt").read_text().split("## run ")[1:]:
            for tool, what, arm, installed in re.findall(r"(?m)^RESULT (\S+) \| ([^|]+) \| (\S+) \| exit \d+ \| installed: (\w+)", run):
                self.assertEqual(seen.setdefault((tool, what, arm), installed), installed)
        self.assertEqual({k for k, v in seen.items() if v == "no"}, {(t, w, "variable-sha256") for t, w in (("pnpm12", "private, a commit"), ("pnpm11", "private, a commit"), ("npm", "public, a pull request"), ("npm", "private, a pull request"))})
        self.assertEqual(len(seen), 27)

    def test_the_clones(self):
        rows = [x.split("\t") for x in (HERE / "results/cloned-by-git-3.tsv").read_text().splitlines() if not x.startswith("#")]
        self.assertEqual({r[1] for r in rows if r[0] == "today" and r[2] != "works"}, set())
        self.assertEqual({r[1] for r in rows if r[0] == "by3" and r[2] == "fails"}, {"git 2.34.1", "git 2.43.0", "jj", "gitoxide", "gitui"})


if __name__ == "__main__":
    unittest.main()
