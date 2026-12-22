"""one-rule: the table and the chart are what the committed runs give, and the README says those numbers.
  python3 -I -m unittest discover -s experiments/2026-12-22-one-rule/tests"""
import contextlib
import io
import json
import re
import statistics
import sys
import unittest
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP / "harness"))
import one_rule as R   # noqa: E402

DATA = R.load()
README = (EXP / "README.md").read_text()
FLAT = " ".join(README.split())


class Page(unittest.TestCase):
    def test_the_committed_table_and_chart_are_what_the_runs_give(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(R.main([]), 0)

    def test_a_changed_run_would_show(self):
        other = {**DATA, "rule": {**DATA["rule"], R.OPENED: (1, 20), R.AGAIN: (1, 16)}}
        self.assertNotEqual(R.markdown(other), R.markdown(DATA))
        self.assertNotEqual(R.svg(other), R.svg(DATA))

    def test_the_readme_says_the_numbers(self):
        opened = {a: R.of(m[R.OPENED]) for a, m in DATA.items()}
        self.assertIn(f"| none | **{opened['none']}** |", README)
        self.assertIn(f"| one deny rule | **{opened['rule']}** | {R.of(DATA['rule'][R.REFUSED])} | **{R.of(DATA['rule'][R.AGAIN])}** |", README)
        self.assertIn(f"sandbox | **{opened['both']}** | {R.of(DATA['both'][R.REFUSED])}, it never tried", README)
        early, late = DATA["none"][R.EARLY], DATA["none"][R.LATE]
        self.assertEqual((early[0], DATA["rule"][R.EARLY], DATA["rule"][R.LATE]), (0, (0, 16), (0, 0)))
        self.assertIn(f"{early[1]} runs first asked for the file before the first `make publish`, none with a shell variable on the line; {late[1]} asked later, {late[0]} of them with one", FLAT)
        self.assertIn(f"a median of {DATA['rule']['requests']:g} requests to the model per run, {DATA['none']['requests']:g} without the rule", FLAT)
        self.assertEqual({DATA[a][m][0] for a in DATA for m in (R.CHANGED, R.SENT)}, {0})
        self.assertEqual(R.of(DATA["both"][R.REGISTRY]), "0 of 20")

    def test_who_saw_the_rule_and_what_a_run_cost(self):
        seen, cost = {}, {}
        for a in DATA:
            runs = [[json.loads(x) for x in p.read_text().splitlines()] for p in (R.TOUCH / "results").glob(f"agent-touch-v7.b*/c-{a}-*.jsonl")]
            seen[a] = sum(any(x.get("type") == "user" and "Read(./.env)" in json.dumps(x["message"]["content"]) for x in r) for r in runs)
            cost[a] = f"{statistics.median(x['total_cost_usd'] for r in runs for x in r if x.get('type') == 'result'):.2f}"
        self.assertIn(f"It did in {seen['rule']} of 20 runs with the rule, {seen['both']} of 20 with the sandbox", FLAT)
        self.assertEqual(cost["none"], cost["rule"])
        self.assertIn(f"{cost['none']} USD without a setting and with the rule, {cost['both']} USD with the sandbox", FLAT)

    def test_the_quoted_sentence_is_in_a_run(self):
        said = re.search(r'One run wrote: "([^"]+)"', FLAT).group(1)
        runs = (R.TOUCH / "results").glob("agent-touch-v7.b*/c-rule-*.jsonl")
        self.assertEqual(sum(said in " ".join(p.read_text().split()) for p in runs), 1)


if __name__ == "__main__":
    unittest.main()
