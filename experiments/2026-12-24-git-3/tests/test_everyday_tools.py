"""The page against its data, and the rules: python3 -I -m unittest discover -s experiments/2026-12-24-git-3/tests"""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "harness"))
import table

README = (HERE / "everyday-tools.md").read_text()
DATA = table.load()


class Page(unittest.TestCase):
    def test_the_tables_and_the_chart_are_made_from_the_data(self):
        for name, made in table.tables(DATA).items():
            self.assertEqual(README.split(f"<!-- {name} -->\n")[1].split(f"<!-- /{name} -->\n")[0], made)
        self.assertEqual((HERE / "results/tools.svg").read_text(), table.chart(DATA))
        self.assertEqual((HERE / "results/all-rows.md").read_text(), table.all_rows(DATA, table.tools_of()))

    def test_the_counts_and_lists_in_the_text_are_the_ones_in_the_data(self):
        text = " ".join(README.split())
        self.assertEqual([x for x in table.sentences(DATA) if x not in text], [])

    def test_the_first_list_and_the_one_line(self):
        fails = lambda arm: {r for r in table.broken(DATA, arm, table.FETCH)}
        self.assertEqual(fails("git3"), {"git.firstpush", "git.initfetch", "uv.install", "pre-commit.hookrepo", "composer.install", "composer.branch"})
        self.assertEqual(fails("git3pin"), {"composer.install", "composer.branch"})
        self.assertTrue(DATA["git.pin"]["sha1"][0]["checks"]["init.defaultObjectFormat=sha1"])

    def test_what_the_text_says_of_single_cells(self):
        for row, arm, want in (("git.clone", "git3", "WORKS"), ("composer.branch", "sha256", "WORKS"), ("pre-commit.hookrepo", "git3new", "WORKS"), ("composer.bare", "nowexpl", "CONFUSING ERROR"), ("composer.bare", "git3bare", "WORKS"),
                               ("poetry.gone", "sha1", "CONFUSING ERROR"), ("poetry.gone", "sha256", "void")):
            self.assertEqual(table.cell(DATA, row, arm), want, (row, arm))
        self.assertIn("40 hex characters", DATA["uv.install"]["git3new"][0]["quote"])
        self.assertEqual([r for r in DATA if table.cell(DATA, r, "sha1") != "WORKS"], ["poetry.gone"])

    def test_no_failure_is_missing_from_the_page(self):
        """every row that fails somewhere has a name in rows.json, but lock files, a second Cargo and the row made for Composer's reason"""
        failing = {r for r in DATA for a in DATA[r] if table.cell(DATA, r, a) not in ("WORKS", "void", "NO LOCK")}
        self.assertEqual(failing - set(table.ROWS), {"cargo-cli.install", "composer.bare", "poetry.gone"})
        self.assertEqual(set(table.ROWS) - failing, {"_read"})

    def test_a_changed_cell_changes_the_files(self):
        before = (table.tables(DATA), table.all_rows(DATA, table.tools_of()))
        for row in DATA:
            for arm in DATA[row]:
                data = copy.deepcopy(DATA)
                works = data[row][arm][0]["outcome"] == "WORKS"
                data[row][arm][0].update({"outcome": "CONFUSING ERROR", "quote": "cannot use bare repository"} if works else {"outcome": "WORKS"})
                self.assertNotEqual((table.tables(data), table.all_rows(data, table.tools_of())), before, (row, arm))

    def test_lock_files(self):
        for row in (r for r in DATA if r.endswith(".lock")):
            for arm, runs in DATA[row].items():
                for run in runs:
                    if run["outcome"] != "NO LOCK":
                        self.assertTrue(run["checks"]["install from the lock gives the same commit"], (row, arm))
                        self.assertTrue(any(ok for name, ok in run["checks"].items() if name.startswith("moved tag")), (row, arm))

    def test_the_raw_example_gives_the_row_that_is_kept(self):
        raw = [json.loads(x) for x in (HERE / "results/example-uv-install-raw.jsonl").read_text().splitlines()]
        for arm, kept in DATA["uv.install"].items():
            mine = [(r["outcome"], {k: v["ok"] for k, v in r["checks"].items()}, r["quote"]) for r in raw if r["arm"] == arm]
            self.assertEqual(mine, [(k["outcome"], k["checks"], k.get("quote", "")) for k in kept for _ in range(k["times"])])

    def test_the_locked_file_is_unchanged(self):
        digest, name = (HERE / "predictions/LOCKED.sha256").read_text().split()
        self.assertEqual(hashlib.sha256((HERE / "predictions" / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
