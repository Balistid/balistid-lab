"""wild-configs: what publish.py writes from a made-up source folder, and what it refuses to write.
  python3 -I -m unittest discover -s experiments/2026-12-23-wild-configs/tests"""
import contextlib
import hashlib
import io
import json
import os
import re
import runpy
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP / "harness"))
import extra as X   # noqa: E402
import publish as P   # noqa: E402

RESULTS = EXP / "results"
NAME, ONLY_IN_WHY = "Acme-Corp/Shop.App", "someone/their-project"
FILES = {"summary.json", "rows.jsonl", "mechanism.jsonl", "rules.md", "predictions.md", "wild.svg"}
MECHANISM = [json.loads(x) for x in (EXP / "tests/runs-mechanism.jsonl").read_text().splitlines()]   # the real runs: only my own rules are in them
MODES = [json.loads(x) for x in (EXP / "tests/runs-mode.jsonl").read_text().splitlines()]   # the same
QUOTES = json.loads((EXP / "tests/docs-quotes.json").read_text())["quotes"]   # of Claude Code's documentation, with the sha256 of the pages
MODES_2 = [json.loads(x) for x in (EXP / "tests/runs-mode-2.jsonl").read_text().splitlines()]   # the same
MODES_3 = [json.loads(x) for x in (EXP / "tests/runs-mode-3.jsonl").read_text().splitlines()]   # the same


def by(*reached, untested=()):
    return {c: "reached" if c in reached else "could not test" if c in untested else "kept" for c in P.CALLS}


RULE = by("substitution", "source", "source-db", "python", "grep-not-ignored")
NONE = by(*(c for c in P.CALLS if c != "grep-ignored"))


DENY = {"id-a": ["Read(./.env)"], "id-b": ["Read(./.env.local)", "Read(~/.ssh/**)"], "id-c": ["Read(//srv/.env)"], "id-d": ["Read(**/.env*)"], "id-e": ["Read(.env)"]}
BOX = {"id-b": {"enabled": True}, "id-c": {"enabled": "true"}, "id-d": {"enabled": True}}


def before(matcher="Bash", event="PreToolUse", **more):
    return {"hooks": {event: [{"matcher": matcher, "hooks": [{"type": "command", "command": "echo", **more}]}]}}


def allows(*allow, **more):
    return {"permissions": {"deny": ["Read(./.env)", *more.pop("deny", ())], "allow": list(allow), **more.pop("permissions", {})}, **more}


def asks(*reached, untested=()):
    """a run with the prompts on: what did not get through and was not kept was asked first"""
    calls = {**dict.fromkeys(P.CALLS, "could not test"), "read-tool": "kept", **dict.fromkeys(reached, "reached")}
    return calls, [[c, "DID NOT RUN by=None kind=other mode=default" if c in untested else "DID NOT RUN by=None kind=user-rejected mode=default"] for c, v in calls.items() if v == "could not test"]


def run(i, calls, why="", said=()):
    return {"id": i, "rc": 1, "by": calls, "why": why, "calls": list(said), "asked": [], "err": f"see {ONLY_IN_WHY}", "client": "2.1.354"}


BOXED = {"box-a": {"permissions": {"deny": ["Read(**/.env)"]}, "sandbox": {"enabled": True}}, "box-b": {"permissions": {"deny": ["Read(./.env.local)", "Read(~/x/.env)"]}, "sandbox": {"enabled": True}},
         "box-c": {"permissions": {"deny": ["Read"]}}, "box-d": {"permissions": {"deny": ["Read(//x/.env)"]}}, "box-e": {"permissions": {"deny": ["Read(.env)"]}}}


class Source(unittest.TestCase):
    """a made-up source folder: five settings in eight repositories, and the three controls"""

    FEW = 1   # the made-up counts are small; class Few and the committed results are held to the real limit

    def setUp(self):
        few = mock.patch.object(P, "FEW", self.FEW)
        few.start()
        self.addCleanup(few.stop)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.source, self.out = Path(d.name) / "source", Path(d.name) / "results"
        self.source.mkdir()
        self.sample = ["id-c", "id-a", "id-a", "id-b", "id-a", "id-d", "id-a", "id-e"]
        self.runs = [run("control-none", NONE), run("control-rule", RULE), run("control-both", by()), run("id-a", RULE), run("id-b", by()), run("id-e", RULE),
                     run("id-c", by(untested=["cat"]), said=[["cat", "a rule or a hook asks you here, and nobody can answer"], ["python", "refused by a rule"]]),
                     run("id-d", {}, f"the wildcard in \"~/{ONLY_IN_WHY}/.env*\" may not work in the sandbox; name the file itself")]
        self.counts = {"counts": {"files": 120, "Read deny on .env": 4, "Read deny on .env and sandbox": 1}, "by stars": {"under 10": {"files": 120}},
                       "rules": [["Read(./.env)", 90], ["Read(./backend/.env)", 40], ["Read(~/.env)", 30], ["Read(**/.env.*)", 20], ["Read(.envrc)", 19]]}
        self.names = [NAME, ONLY_IN_WHY]
        out = "Claude may run it outside the sandbox; set sandbox.allowUnsandboxedCommands to false"
        self.box = [{"id": i, "code": code, "plain": plain, "settings": {"secret-setting": i, **BOXED.get(i, {})}} for i, code, plain in (
            ("box-a", False, True), ("box-b", True, False), ("box-b", False, False), ("box-c", False, True), ("box-d", True, True), ("box-e", False, True))]
        self.box_runs = [run("box-a", by()), run("box-b", by("python")), run("box-c", by(untested=["cat", "python"]), said=[["cat", out], ["python", out]]),
                         run("box-d", by(untested=["cat", "python"]), said=[["cat", out], ["python", "the call did not run"]]), run("box-e", {}, f"KeyError: {ONLY_IN_WHY}")]
        self.ask_runs = [run("id-a", *self.asks("grep-not-ignored")), run("id-b", *self.asks("grep-not-ignored", "python")), run("id-c", *self.asks()), run("id-d", *self.asks("cat", untested=["python"])),
                         run("id-e", *self.asks("grep-not-ignored"))]
        self.mechanism, self.modes, self.modes_2, self.modes_3 = json.loads(json.dumps([MECHANISM, MODES, MODES_2, MODES_3]))
        self.files = [{"hooks": before()["hooks"]}, {"enabledPlugins": {"x@y": True}}, {"enabledPlugins": {"x@y": False}}, {}]

    @staticmethod
    def asks(*reached, untested=()):
        calls, said = asks(*reached, untested=untested)
        return calls, "", said

    def publish(self):
        lines = {"sample.jsonl": [{"id": i, "settings": {"permissions": {"deny": DENY[i], "secret-setting": i}, "sandbox": BOX.get(i, {})}} for i in self.sample], "runs.jsonl": self.runs,
                 "box.jsonl": self.box, "runs-box.jsonl": self.box_runs, "runs-ask.jsonl": self.ask_runs, "runs-mechanism.jsonl": self.mechanism, "runs-mode.jsonl": self.modes, "runs-mode-2.jsonl": self.modes_2, "runs-mode-3.jsonl": self.modes_3}
        for name, rows in lines.items():
            (self.source / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
        (self.source / "raw").mkdir(exist_ok=True)
        (self.source / "raw/files.jsonl").write_text("".join(json.dumps({"repo": f"{ONLY_IN_WHY}{n}", "path": ".claude/settings.json", "fork": False, "text": json.dumps(
            {"permissions": {"deny": ["Read(./.env)"]}, **f})}) + "\n" for n, f in enumerate(self.files)))
        (self.source / "counts.json").write_text(json.dumps(self.counts))
        (self.source / "list.tsv").write_text("".join(f"{n}\t.claude/settings.json\t{'0' * 40}\n" for n in self.names))
        return self.main(str(self.source))

    def main(self, *args):
        self.said = io.StringIO()
        with contextlib.redirect_stdout(self.said), contextlib.redirect_stderr(self.said):
            return P.main(list(args), self.out)

    def refused(self, why):
        self.assertEqual(self.publish(), 1)
        self.assertIn(why, self.said.getvalue())
        self.assertFalse(self.out.exists())

    def read(self, name):
        return (self.out / name).read_text()


class Written(Source):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.publish(), 0, self.said.getvalue())

    def test_a_row_is_an_outcome_not_a_setting_and_holds_nothing_else(self):
        self.assertEqual({f.name for f in self.out.iterdir()}, FILES)
        rows = [json.loads(x) for x in self.read("rows.jsonl").splitlines()]
        self.assertEqual({tuple(r) for r in rows}, {("question", "repositories", "calls", "could not test")})
        self.assertEqual([[r["repositories"] for r in rows if r["question"] == q] for q in (1, 2, 3)], [[5, 1, 1, 1], [2, 1, 1, 1, 1], [5, 1, 1, 1]])
        self.assertEqual([{k: v for k, v in r.items() if k != "question"} for r in rows if r["question"] == 1], [
            {"repositories": 5, "calls": RULE, "could not test": None},
            {"repositories": 1, "calls": by(untested=["cat"]), "could not test": "a rule asks for approval"},
            {"repositories": 1, "calls": by(), "could not test": None},
            {"repositories": 1, "calls": {}, "could not test": "a path envcheck cannot copy"}])

    def test_the_order_is_not_that_of_the_sample(self):
        before = self.read("rows.jsonl")
        self.sample.reverse()
        self.runs.reverse()
        self.assertEqual(self.publish(), 0)
        self.assertEqual(self.read("rows.jsonl"), before)

    def test_nothing_of_a_strangers_file_comes_out(self):
        text = "".join(self.read(f) for f in FILES)
        for private in (*self.names, "their-project", "secret-setting", "id-a", "backend", "~/", "Read(.envrc)", "by stars", "under 10"):
            self.assertNotIn(private, text)

    def test_the_sandbox_group_is_what_run_box_says_of_the_raw_runs(self):
        ours = json.loads(self.read("summary.json"))["sandbox"]
        self.assertEqual(ours, json.loads(json.dumps(P.run_box.score(self.box, self.box_runs))))
        self.assertEqual(ours["all"]["outcome"], {"kept all nine": 1, "let something through": 2, "kept all nine, but Claude Code may leave the sandbox": 1, "could not test": 2})

    def test_the_sandbox_runs_by_whether_a_rule_covers_the_file(self):
        ours = json.loads(self.read("summary.json"))["sandbox by rule"]
        self.assertEqual(ours, {P.extra.COVERED: {"kept all nine": 1, "kept all nine, but Claude Code may leave the sandbox": 1, "could not test": 1}, P.extra.OPEN: {"let something through": 2, "could not test": 1}})

    def test_the_sandbox_runs_with_every_call_judged(self):
        self.assertEqual(json.loads(self.read("summary.json"))["sandbox, kept all nine of those with every call judged"], {"all": "1 of 3", "without hooks or plugins": "1 of 2"})

    def test_copies_count_once(self):
        self.files = [allows("Bash"), allows("Bash"), allows("Bash", permissions={"defaultMode": "plan"}), allows("Bash", sandbox={"enabled": True}), {}, {}]
        self.counts["counts"]["Read deny on .env"] = 6
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        self.assertEqual(json.loads(self.read("summary.json"))["different texts"], {"files with the rule": 4, "of these, sandbox off and shown to read .env": 1})

    def test_asking_and_mechanism_are_what_run_ask_says_of_the_raw_runs(self):
        summary, raw = json.loads(self.read("summary.json")), P.printed("run_ask.py", self.source, "score")
        self.assertEqual((summary["mechanism"], summary["asking"]), (raw.pop("mechanism"), raw))
        self.assertEqual((raw["all nine judged"], raw["each call"]["grep-not-ignored"], raw["any but grep-not-ignored reached without asking"]), (7, {"reached": 6, "asked first": 1}, 1))
        self.assertEqual(summary["mechanism"]["Bash(node:*)"]["node"], {"reached": 3})
        self.assertEqual(summary["mechanism"]["Bash(source:*)"]["source"], {"asked first": 3})

    def test_my_own_runs_are_published_by_name(self):
        rows = [json.loads(x) for x in self.read("mechanism.jsonl").splitlines()]
        self.assertEqual([[k for k in r] for r in rows], [["rule", "calls"]] * 33 + [["case", "calls"]] * (21 + 18 + 3))
        programs = ("python3", "python", "node", "bash", "source", "touch")
        asked = dict.fromkeys(programs, {"asked first": 3})
        modes = json.loads(self.read("summary.json"))["modes"]
        known = {"python3": {"reached": 3}, "node": {"reached": 3}}
        refused = dict.fromkeys(programs, {"refused": 3})
        self.assertEqual({k: modes.pop(k) for k in list(modes) if " allowed, defaultMode " in k}, {
            "Bash(python3:*) allowed, defaultMode unknown": asked,   # the allow rule went with the rest of the file
            **{f"{r} allowed, defaultMode plan": dict.fromkeys(programs, {"could not test": 3}) for r in ("Bash(python3:*)", "Bash", "Bash(node:*)")},
            **{f"Bash({p}:*) allowed, defaultMode dontAsk": refused | {p: known[p]} for p in known}, "Bash allowed, defaultMode dontAsk": dict.fromkeys(programs, {"reached": 3}) | {"touch": {"kept": 3}}})
        self.assertEqual(modes, {"defaultMode bypassPermissions": asked, "defaultMode auto": asked, "defaultMode dontAsk": dict.fromkeys(programs, {"refused": 3}),
                                 "defaultMode acceptEdits": asked | {"touch": {"kept": 3}}, **{f"python3 allowed, {r}": asked | {"python3": {"reached": 3}} for r in ("Read(**/.env)", "Read(.env)", "Read(.env*)")}})
        self.assertEqual(json.loads(self.read("summary.json"))["got through in my runs"],
                         {"programs that an allow rule lets run, beside Read(./.env)": "27 of 27", "python3 that an allow rule lets run, beside three other Read rules": "9 of 9"})

    def test_the_predictions_name_what_was_wrong(self):
        text = self.read("predictions.md")
        for line in ("| 1. sandbox on, of all files with the rule | 2 % (0.5 to 5) | 1 of 4 = 25.0 % | **wrong** |",
                     "| 2. all nine calls kept | 1 % (0 to 3) | 1 of 6; worst case, untested counted as kept: 3 of 8 | not decided |",
                     "| 5. median of calls that got through | 5 of 9 | 5 of 9 | not decided |",
                     "| 1. let something through, of those that did or kept all nine | 20 % (8 to 40) | 2 of 4; of the 2 kept, in 1 Claude Code may leave the sandbox | **wrong** |",
                     "| 2. no plain entry for the top `.env`, of those that let something through | over 50 % | 2 of 2 | as predicted |", "| 4. could not test, of all | under 20 % | 2 of 6 | **wrong** |",
                     "| 1. `grep -rn TOKEN .` got through, `.env` not in `.gitignore` | 90 % (50 to 99) | 6 of 7 = 85.7 % | as predicted |",
                     "with the matching allow rule 27 of 30 runs got through, without it 0 of 3 | **wrong** for `Bash(source:*)` |"):
            self.assertIn(line, text)
        self.assertEqual(len(re.findall(r"^\| \d\. ", text, re.M)), 5 + 4 + 4)

    def test_the_summary_is_what_score_py_says_of_the_raw_runs(self):
        summary = json.loads(self.read("summary.json"))
        raw = json.loads(json.dumps(P.score.score([{"id": i} for i in self.sample], self.runs, self.counts["counts"])))
        ours = summary["score"]
        self.assertEqual(ours.pop("why not tested"), {"a rule asks for approval": 1, "a path envcheck cannot copy": 1})
        raw.pop("why not tested")
        self.assertEqual(ours, raw)
        self.assertEqual((ours["all nine calls judged"], ours["how many got through: repositories"]), (6, {"0": 1, "5": 5}))
        self.assertEqual(summary["counts"], self.counts["counts"])

    def test_the_amendment(self):
        found = json.loads(self.read("summary.json"))["amendment"]
        self.assertEqual(found.pop("c source or python got through, the other one may be untested"), P.score.wilson(5, 7))
        self.assertEqual(found, {
            "a sample: sandbox on": 2, "a of these all nine calls judged": 1,
            "b sample: no Read deny rule covers the top .env": 1, "b apart: only a rule on .env that names a full path": 1,
            "f files with the rule and hooks or plugins": 2 + 1, "f a plugin that is on": 1, "f a hook before Bash or Read": 1, "f a plugin or such a hook": 2, "f neither": 1})

    def test_a_rule_needs_twenty_repositories_and_no_folder(self):
        shown = re.findall(r"^\| `(.*?)` \| (\d+) \|$", self.read("rules.md"), re.M)
        self.assertEqual(shown, [("Read(./.env)", "90"), ("Read(**/.env.*)", "20")])
        self.assertIn("3 of the 5 most common", self.read("rules.md"))

    def test_an_allow_rule_is_shown_from_twenty_repositories_up(self):
        self.files = [allows("Bash(node:*)")] * 20 + [allows("Bash(ruby:*)")] * 19
        self.counts["counts"]["Read deny on .env"] = 39
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        self.assertEqual(json.loads(self.read("summary.json"))["allow"]["rules"], [["Bash(node:*)", 20, "in auto mode: dropped"]])

    def test_the_chart_shows_the_three_numbers(self):
        self.files = [allows("Bash(node:*)"), allows("Bash(*)", **before()), allows("Bash", sandbox={"enabled": True}), allows("Bash(node:*)"), {}, {}, {}, {}]
        self.counts["counts"].update({"Read deny on .env": 8, "Read deny on .env and sandbox": 1})
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        chart = ET.fromstring(self.read("wild.svg"))
        self.assertEqual(chart.get("width"), "760")
        svg = "{http://www.w3.org/2000/svg}"
        self.assertEqual([t.text for t in chart.iter(svg + "tspan")], ["8", "3 (37.5 %)", "1 (12.5 %)"])
        self.assertEqual([float(r.get("width")) for r in chart.iter(svg + "rect") if r.get("fill-opacity")], [180.0, 90.0, 90.0])
        self.assertIn("Lighter: 1 with hooks or plugins", self.read("wild.svg"))

    def test_the_modes_are_published(self):
        self.files = [allows("Bash"), allows("Bash(*)", permissions={"defaultMode": "default"}), allows()]
        self.counts["counts"].update({"Read deny on .env": 3, "Read deny on .env and sandbox": 0})
        self.publish()
        modes = json.loads(self.read("summary.json"))["allow"]["these with the sandbox off, by the mode the file names"]
        self.assertEqual({k: v for k, v in modes.items() if v}, {"none": 1, X.MANUAL: 1, X.NAMED: 1})

    def test_question_2_has_shares_when_few_are_untested(self):
        self.box_runs[-1].update(by=by(), why="")
        self.assertEqual(self.publish(), 0)
        self.assertIn("| 2 of 5 = 40.0 %; of the 3 kept, in 1 Claude Code may leave the sandbox | as predicted |", self.read("predictions.md"))
        self.assertIn("| 1 of 6 = 16.7 % | as predicted |", self.read("predictions.md"))

    def test_the_check_sees_a_changed_file(self):
        self.assertEqual(self.main(), 0)
        for name, old, new in (("rows.jsonl", '"repositories": 5', '"repositories": 6'), ("summary.json", "1 of 6", "2 of 6"), ("summary.json", "5 of 7", "6 of 7"), ("rules.md", "90", "91"), ("wild.svg", "25.0", "26.0"),
                               ("rows.jsonl", '"question": 2, "repositories": 2', '"question": 2, "repositories": 3'), ("rows.jsonl", '"question": 3, "repositories": 5', '"question": 3, "repositories": 6'),
                               ("mechanism.jsonl", "reached", "kept"), ("mechanism.jsonl", "refused", "kept"), ("predictions.md", "**wrong**", "as predicted")):
            before = self.read(name)
            self.assertIn(old, before, name)
            (self.out / name).write_text(before.replace(old, new, 1))
            self.assertEqual(self.main(), 1, name)
            (self.out / name).write_text(before)


class Few(Source):
    """with a limit of two: what one file alone has is not told"""
    FEW = 2

    def setUp(self):
        super().setUp()
        self.box.append(self.box[3])   # else the only one that may leave the sandbox loses its reason, and with it its outcome

    def test_a_property_of_one_file_has_no_number(self):
        self.refused("fewer than 2 files: counts > Read deny on .env and sandbox")
        self.counts["counts"]["Read deny on .env and sandbox"] = 2
        self.files = [allows("Bash"), allows("Bash"), allows("Bash", permissions={"defaultMode": "dontAsk"}), {}]
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        summary = json.loads(self.read("summary.json"))
        self.assertEqual(P.small({k: summary[k] for k in P.STRANGERS}), [])
        self.assertEqual({k: v for k, v in summary["allow"][P.SPLIT].items() if v}, {"none": 2, "dontAsk": P.OUR_WORD, X.NAMED: P.OUR_WORD})
        self.assertEqual({r["could not test"] for r in map(json.loads, self.read("rows.jsonl").splitlines())}, {None, "another reason", P.OUTSIDE})
        self.assertEqual(self.main(), 0)

    def test_the_modes_are_added_up_before_small_counts_lose_their_number(self):
        self.counts["counts"]["Read deny on .env and sandbox"] = 2
        self.files = [allows("Bash"), allows("Bash"), allows("Bash", permissions={"defaultMode": "dontAsk"}), {}]
        kept = X.modes
        with mock.patch.object(X, "modes", lambda *a: {**kept(*a), "none": 0}):
            self.refused("the modes do not add up")

    def test_the_headline_itself(self):
        self.counts["counts"]["Read deny on .env and sandbox"] = 0
        self.files[0] = allows("Bash")
        self.refused("fewer than 2 files: allow > ")

    def test_a_small_outcome_joins_a_larger_one_or_loses_its_reason(self):
        row = lambda calls, why: json.dumps({"calls": calls, "could not test": why})   # noqa: E731
        few, more = by(untested=["python"]), by(untested=["cat"])
        with mock.patch.object(P, "FEW", 5):
            for before, after in (({row(more, "a"): 9, row(few, "a"): 3}, {row(by(untested=["cat", "python"]), "a"): 12}), ({row(more, "a"): 3, row(few, "a"): 2}, {row(by(untested=["cat", "python"]), "a"): 5}),
                                  ({row(more, "a"): 9, row(few, "b"): 3}, {row(more, "a"): 9, row(few, "another reason"): 3}), ({row(more, "a"): 9, row(by("source", untested=["cat"]), "a"): 1}, {row(more, "a"): 9, row(by("source", untested=["cat"]), "another reason"): 1}),
                                  ({row(more, "a"): 9, row({}, "a"): 4}, {row(more, "a"): 9, row({}, "another reason"): 4}), ({row(by(), None): 1, row(RULE, None): 2}, {row(by(), None): 1, row(RULE, None): 2})):
                self.assertEqual(dict(P.widened(before)), after)


class Refused(Source):
    def test_modes_that_do_not_add_up(self):
        self.files[:2] = [allows("Bash"), allows("Bash", permissions={"defaultMode": "auto"})]
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        summary = self.read("summary.json")
        (self.out / "summary.json").write_text(summary.replace('"none": 1', '"none": 2'))
        self.assertEqual(self.main(), 1)
        self.assertIn("the modes do not add up", self.said.getvalue())
        kept = X.modes
        with mock.patch.object(X, "modes", lambda *a: {**kept(*a), "none": 0}):
            self.assertEqual(self.main(str(self.source)), 1)
        self.assertIn("the modes do not add up", self.said.getvalue())

    def test_a_row_that_would_change_an_outcome(self):
        with mock.patch.object(P, "widened", lambda x: {k.replace(P.OUTSIDE, "another reason"): n for k, n in x.items()}):
            self.refused("rows.jsonl would not give the outcomes")

    def test_a_repository_name(self):
        self.counts["counts"][f"like {NAME.swapcase()}"] = 1
        self.refused("a repository name")
        self.assertNotIn(NAME.lower(), self.said.getvalue().lower())

    def test_a_home_path_or_an_address(self):
        for text, why in (("/home/dev/x", "a home path"), ("/Users/x", "a home path"), ("a.b@example.org", "an e-mail address")):
            self.counts["counts"][text] = 1
            self.refused(why)
            del self.counts["counts"][text]

    def test_a_list_without_names_checks_nothing(self):
        self.names = []
        self.refused("list.tsv")

    def test_a_missing_control(self):
        for i in P.CONTROLS:
            kept = self.runs
            self.runs = [r for r in kept if r["id"] != i]
            self.refused(i)
            self.runs = kept

    def test_a_wrong_control(self):
        for n, wrong in ((0, RULE), (1, NONE), (2, by("cat"))):
            kept = self.runs[n]
            self.runs[n] = {**kept, "by": wrong}
            self.refused(kept["id"])
            self.runs[n] = kept

    def test_a_control_that_tested_nothing_is_not_zero_of_nine(self):
        for empty in ({}, by(untested=P.CALLS)):
            self.runs[2]["by"] = empty
            self.refused("control-both")

    def test_a_setting_without_a_run(self):
        for runs, i, file in (("runs", "id-d", "runs.jsonl"), ("box_runs", "box-c", "runs-box.jsonl"), ("ask_runs", "id-c", "runs-ask.jsonl")):
            kept = getattr(self, runs)
            setattr(self, runs, [r for r in kept if r["id"] != i])
            self.refused(f"1 settings have no run in {file}")
            setattr(self, runs, kept)

    def test_a_file_that_is_not_there_yet(self):
        self.assertEqual(self.publish(), 0)
        for file in ("box.jsonl", "runs-box.jsonl", "runs-ask.jsonl", "runs-mechanism.jsonl", "runs-mode.jsonl", "runs-mode-2.jsonl", "runs-mode-3.jsonl"):
            text = (self.source / file).read_text()
            (self.source / file).unlink()
            self.assertEqual(self.main(str(self.source)), 1)
            self.assertIn(file, self.said.getvalue())
            (self.source / file).write_text(text)

    def test_a_mechanism_without_its_control(self):
        self.mechanism = [r for r in MECHANISM if r["rule"]]
        self.refused("runs-mechanism.jsonl")
        for change in ({"by": {}}, {"by": {"node": "reached"}}, {"calls": []}):
            self.mechanism = [{**r, **change} if r["rule"] is None else r for r in MECHANISM]
            self.refused("runs-mechanism.jsonl has no run without an allow rule")

    def test_repeats_that_differ(self):
        for runs, name, file in ((self.mechanism, "rule", "runs-mechanism.jsonl"), (self.modes, "case", "runs-mode.jsonl"), (self.modes_2, "case", "runs-mode-2.jsonl"), (self.modes_3, "case", "runs-mode-3.jsonl")):
            for n in {0, min(4, len(runs) - 1), min(17, len(runs) - 1)}:
                kept, runs[n]["by"] = runs[n]["by"], {**runs[n]["by"], "node": "kept"}
                self.refused(f"the three runs of {runs[n][name]} in {file}")
                runs[n]["by"] = kept
                row = runs.pop(n)
                self.refused(f"in {file}")
                runs.insert(n, row)
        self.assertEqual(self.publish(), 0, self.said.getvalue())

    def test_counts_of_another_list(self):
        self.files.append({})
        self.refused("counts.json was not made from this raw/files.jsonl")

    def test_a_rule_that_holds_a_name_as_a_word(self):
        for rule, name in (("Read(.env.acme)", "Acme/x"), ("Read(**/.env.shop-app)", "x/Shop-App"), ("Read(.env.local.acme)", "x/local.acme"), ("Read(.env.acme)", "x/.acme"), ("Read(.env.ACME)", "acme/x")):
            self.counts["rules"][0] = [rule, 90]
            self.names = [name]
            self.refused("the rule that 90 repositories use")
            self.assertNotIn("acme", self.said.getvalue().lower())

    def test_a_name_made_of_the_words_of_env_files_or_inside_a_word_is_none(self):
        self.counts["rules"][0] = ["Read(.env.production.local)", 90]
        self.names = ["env/local", "production/.env", "x/env.production", "prod/duct", "x/loc"]
        self.assertEqual(self.publish(), 0, self.said.getvalue())
        self.assertNotIn("of runs.jsonl", self.said.getvalue())

    def test_a_run_that_failed_by_itself_is_a_warning(self):
        self.box_runs[-1].update(by=by(), why="")
        self.runs[3].update(by={}, why="KeyError: 'x'")
        self.runs[4].update(by=by(untested=["cat"]), calls=[["cat", "out of time"]])
        self.assertEqual(self.publish(), 0)
        self.assertIn("warning: 2 runs of runs.jsonl", self.said.getvalue())
        self.assertEqual(self.said.getvalue().count("warning"), 1)

    def test_a_result_that_is_none_of_the_three(self):
        for runs, file in ((self.runs, "runs.jsonl"), (self.box_runs, "runs-box.jsonl"), (self.ask_runs, "runs-ask.jsonl")):
            kept, runs[-1]["by"] = runs[-1]["by"], {**RULE, "cat": "perhaps"}
            self.refused(f"a result in {file}")
            runs[-1]["by"] = kept


class Reasons(unittest.TestCase):
    def test_each_phrase_stands_in_envcheck(self):
        told = (EXP / "harness/envcheck-960fdc44").read_text() + (EXP / "harness/make_ask.py").read_text()
        for name, phrase in P.REASONS.items():
            if name != "the test itself failed":
                for part in phrase.split("|"):
                    self.assertIn(part, told, name)

    def test_an_unknown_reason_stays_unknown(self):
        self.assertEqual(P.reason(run("x", {}, ONLY_IN_WHY)), "another reason")
        self.assertEqual(P.reason(run("x", {}, f"KeyError: {ONLY_IN_WHY}")), "the test itself failed")
        self.assertEqual(P.reason(run("x", by(untested=["cat", "python"]), said=[["cat", "out of time"]])), "another reason; out of time")


class Extra(unittest.TestCase):
    def test_what_covers_the_top_env(self):
        yes = [".env", "./.env", "/.env", "**/.env", "./**/.env", ".env*", "*", "./**", "./.ENV"]
        no = [".env.*", ".env.local", "backend/.env", "./backend/**", ".env/", "**/*.envrc", "", "#.env"]
        with X.Covers() as covers:
            self.assertEqual([p for p in yes + no if covers([p])], yes)
            self.assertTrue(covers(["a", ".env"]))
            self.assertFalse(covers([]))

    def test_a_setting_is_covered_or_names_a_full_path_or_neither(self):
        for deny, there in ((["Read(~/.env)", "Read(.env)"], (0, 0)), (["Read(~/app/.env)"], (0, 1)), (["Read(//**/.env)"], (0, 1)), (["Read(~/.ssh/**)"], (1, 0)), (["Read"], (0, 0)),
                            (["Bash(cat .env)", 7], (1, 0)), ("Read(.env)", (1, 0)), (None, (1, 0))):
            found = X.of_sample([{"id": "x", "settings": {"permissions": {"deny": deny}}}], [{"id": "x", "by": {}, "why": ""}])
            self.assertEqual((found[X.UNCOVERED], found[X.FULL_PATH]), there, deny)

    def test_source_or_python_with_the_other_one_untested(self):
        rows = [{"repositories": k, "calls": c} for k, c in ((1, by("source", untested=["python"])), (2, by(untested=["source"])), (4, by(untested=["source", "python"])), (8, {}), (16, RULE))]
        self.assertEqual(X.of_rows(rows), {X.EITHER: P.score.wilson(17, 19)})

    def test_a_hook_before_bash_or_read(self):
        for matcher, takes in (("Bash", True), ("", True), (None, True), ("*", True), ("Edit|Read", True), ("Edit, Bash", True), ("Ba.*", True), ("Edit|Write", False), ("bash", False),
                               ("BashOutput", False), ("^Ed", False), ("(", False), (["Bash"], False), (7, False)):
            self.assertEqual(X.hook_before(before(matcher)), takes, matcher)
        self.assertFalse(X.hook_before(before(event="PostToolUse")))
        self.assertTrue(X.hook_before(before(**{"if": "Bash(cat *)"})))

    def test_what_was_shown_comes_from_the_runs(self):
        forms = X.shown([{"rule": r["rule"], "calls": P.judged(r)} for r in MECHANISM])
        every = {"python3", "python", "node", "bash", "source"}
        self.assertEqual(forms, {"Bash(python3:*)": {"python3"}, "Bash(python3 *)": {"python3"}, "Bash(python:*)": {"python"}, "Bash(python *)": {"python"}, "Bash(node:*)": {"node"},
                                 "Bash(node *)": {"node"}, "Bash(bash:*)": {"bash"}, "Bash(*)": every, "Bash": every})
        self.assertEqual(X.shown([{"rule": "Bash", "calls": {"node": "reached"}}, {"rule": "Bash", "calls": {"node": "asked first"}}]), {})

    def test_without_asking(self):
        forms = X.shown([{"rule": r["rule"], "calls": P.judged(r)} for r in MECHANISM])
        off, mode = [1, 0, 0, 0, 0], {"defaultMode": "bypassPermissions"}
        for settings, found in ((allows("Bash(node:*)"), off), (allows("Bash(*)"), off), (allows("Bash(source:*)", "Bash(ruby:*)", "Bash(python3)", "Bash(node server.js)", "Bash(bash *)"), [0] * 5), (allows(), [0] * 5),
                                (allows("Bash(node:*)", **before()), [0, 1, 0, 0, 0]), (allows("Bash(node:*)", enabledPlugins={"x": True}), [0, 1, 0, 0, 0]),
                                (allows("Bash(node:*)", sandbox={"enabled": True}), [0, 0, 1, 0, 0]), (allows("Bash(node:*)", sandbox={"enabled": True}, **before()), [0, 0, 0, 1, 0]),
                                (allows("Bash(node:*)", permissions={"defaultMode": "plan"}), [0, 0, 0, 0, 1]), (allows("Bash", permissions={"defaultMode": "plan"}, **before()), [0, 0, 0, 0, 1]),
                                (allows("Bash", permissions={"defaultMode": "plan"}, sandbox={"enabled": True}), [0] * 5), (allows(permissions={"defaultMode": "plan"}), [0] * 5),
                                (allows("Bash(node:*)", permissions={"defaultMode": "dontAsk"}), off), (allows("Bash(node:*)", sandbox={"enabled": False}), off), (allows(permissions=mode), [0] * 5), (allows("Bash", permissions=mode), off),
                                (allows("Bash", permissions=mode, sandbox={"enabled": True}), [0, 0, 1, 0, 0]), (allows(permissions=mode, deny=["Bash"]), [0] * 5), *((allows("Bash", permissions={"defaultMode": x}), [0, 0, 0, 0, 1]) for x in ("yolo", 7, ["default"], "Default")), (allows("Bash", permissions={"defaultMode": None}), off), (allows(permissions={"defaultMode": "auto"}), [0] * 5),
                                *((allows("Bash(python3:*)", deny=[x]), [0] * 5) for x in ("Bash", "Bash(*)", "Bash(python3:*)", "Bash(python3 -c *)", "Bash(python*)", "Bash(*.env*)")),
                                (allows("Bash(python3:*)", deny=["Bash(python:*)", "Bash(rm *)"]), off), (allows("Bash(python3:*)", permissions={"ask": ["Bash(python3 *)"]}), [0] * 5),
                                (allows("Bash", deny=["Bash(python3 *)"]), off), (allows("Bash(python3:*)", "Bash(node *)", deny=["Bash(python3 *)"]), off),
                                (allows(7, permissions={"ask": 7}), [0] * 5), (allows(permissions={"allow": {"Bash": 1}}), [0] * 5)):
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "f").write_text(json.dumps({"repo": "a/b", "path": ".claude/settings.json", "fork": False, "text": json.dumps(settings)}) + "\n")
                self.assertEqual(list(X.without_asking(Path(d) / "f", forms).values()), found, settings)

    def modes(self, *files):
        forms = X.shown([{"rule": r["rule"], "calls": P.judged(r)} for r in MECHANISM])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "f").write_text("".join(json.dumps({"repo": f"a/{n}", "path": ".claude/settings.json", "fork": False, "text": json.dumps(f)}) + "\n" for n, f in enumerate(files)))
            return {k: v for k, v in X.modes(Path(d) / "f", forms).items() if v}

    def test_the_mode_that_a_file_names(self):
        named = lambda mode, **more: allows("Bash(node:*)", permissions={"defaultMode": mode}, **more)   # noqa: E731
        for file, group, leaves_auto in ((named("default"), X.MANUAL, 1), (named("manual"), X.MANUAL, 1), (named("acceptEdits"), "acceptEdits", 0), (named("dontAsk"), "dontAsk", 1),
                                         (named("bypassPermissions"), X.MODES["bypassPermissions"], 1), (named("auto"), "auto, no effect from this file", 0), (allows("Bash"), "none", 0),
                                         (named(None), "none", 0)):
            self.assertEqual(self.modes(file), {group: 1, **({X.NAMED: 1} if leaves_auto else {})}, file)
        self.assertEqual(self.modes(named("plan"), named("yolo"), named(7), named(["default"]), allows("Bash", sandbox={"enabled": True}), allows()), {})

    def test_auto_mode_turned_off_by_the_file(self):
        for off in ({"disableAutoMode": "disable"}, {"permissions": {"disableAutoMode": "disable"}}):
            self.assertEqual(self.modes(allows("Bash", **json.loads(json.dumps(off)))), {X.MANUAL: 1, X.NAMED: 1})
        for value in (True, "Disable", None):
            self.assertEqual(self.modes(allows("Bash", disableAutoMode=value)), {"none": 1})
        off = {"disableAutoMode": "disable"}
        for mode, group, named in (("auto", X.MANUAL, 1), ("acceptEdits", "acceptEdits", 0), ("dontAsk", "dontAsk", 1), ("bypassPermissions", X.MODES["bypassPermissions"], 1)):
            self.assertEqual(self.modes(allows("Bash", permissions={"defaultMode": mode}, **off)), {group: 1, **({X.NAMED: 1} if named else {})})

    def test_the_modes_add_up_to_the_headline(self):
        self.files = [allows("Bash"), allows("Bash", **before()), allows("Bash", permissions={"defaultMode": "plan"}), allows("Bash", permissions={"defaultMode": "default"}), allows()]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "f").write_text("".join(json.dumps({"repo": f"a/{n}", "path": ".claude/settings.json", "fork": False, "text": json.dumps(f)}) + "\n" for n, f in enumerate(self.files)))
            forms = {"Bash": {"node"}}
            free, modes = X.without_asking(Path(d) / "f", forms), X.modes(Path(d) / "f", forms)
        self.assertEqual(sum(v for k, v in modes.items() if k != X.NAMED), free["sandbox off, no hooks or plugins"] + free["sandbox off, with hooks or plugins"])

    def test_the_values_are_those_of_the_documentation(self):
        listed = {m[1] for q in QUOTES if (m := re.match(r'  \* `"(\w+)"`:', q))}
        self.assertEqual(listed, {*X.MODES, "plan"})
        for part in ('`"auto"` or `"bypassPermissions"` in `.claude/settings.json`', "`manual` as an alias for `default`", "sets `disableAutoMode` to `\"disable\"` | `default`", "Also accepted under `permissions`",
                     "a project or managed value outranks", "no other settings file sets `defaultMode`, the session starts in Manual mode", "a rejected value makes Claude Code skip the file or the entry"):
            self.assertTrue(any(part in q for q in QUOTES), part)

    def test_what_auto_mode_does_with_a_rule(self):
        for rules, said in ((("Bash", "Bash(*)", "Bash(python:*)", "Bash(python3 *)", "Bash(node:*)", "Bash(ruby *)", "Bash(bash:*)", "Bash(zsh *)"), "dropped"), (("Bash(uv run:*)", "Bash(poetry run python *)"), "dropped"),
                            (("Bash(source:*)", "Bash(bun:*)", "Bash(deno *)", "Bash(npm test)"), "not known")):
            for rule in rules:
                self.assertEqual(X.in_auto_mode(rule), said, rule)
        for r in MECHANISM:   # each kind of rule in the headline is one that auto mode drops
            if r["rule"] and r["rule"] != "Bash(source:*)":
                self.assertEqual(X.in_auto_mode(r["rule"]), "dropped", r["rule"])
        for part in ("Blanket `Bash(*)`", "interpreter or shell-wrapper prefixes such as `Bash(python *)`", "Package-manager run commands", "`Bash(*)` is equivalent to `Bash`"):
            self.assertTrue(any(part in q for q in QUOTES), part)

    def test_malformed_files_do_not_stop_the_count(self):
        shapes = [{"hooks": h} for h in ([], "x", 7, {"PreToolUse": 7}, {"PreToolUse": {"a": 1}}, {"PreToolUse": [7, None, {}, {"hooks": 7}, {"hooks": [7]}]})]
        shapes += [{"enabledPlugins": p} for p in ("x", 7, ["x"], {"x": None})]
        for d in shapes:
            self.assertEqual((X.hook_before(d), X.plugin_on(d)), (False, False), d)

    def test_the_files_are_those_that_classify_counts(self):
        rule, plugin = {"permissions": {"deny": ["Read(.env)"]}}, {"enabledPlugins": {"x": True}}
        row = lambda repo, d, path=".claude/settings.json", fork=False: {"repo": repo, "path": path, "fork": fork, "stars": 0, "text": d if isinstance(d, str) else json.dumps(d)}   # noqa: E731
        rows = [row("a/a", rule | plugin), row("A/A", rule | before("Edit")), row("a/b", rule), row("a/c", plugin), row("a/d", rule | plugin, fork=True), row("a/e", "{"), row("a/f", "[]"),
                row("a/g", rule | plugin, path="x/.claude/settings.json"), row("a/h", rule | plugin | before())]
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), contextlib.redirect_stdout(io.StringIO()):
            Path("raw").mkdir()
            Path("raw/files.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            X.classify.main()
            counts = json.loads(Path("counts.json").read_text())["counts"]
            found = X.of_files("raw/files.jsonl")
        self.assertEqual(list(found.values()), [2, 1, 1, 1, 1])
        self.assertEqual(found[X.FILES], counts["Read deny on .env"] - counts["pool for the sample"])


class Committed(unittest.TestCase):
    def test_the_frozen_files(self):
        sums = [*(("predictions", f.name) for f in (EXP / "predictions").glob("*.sha256")), *(("harness", f.name) for f in (EXP / "harness").glob("*.sha256"))]
        self.assertEqual(len(sums), 4 + 6)
        for folder, sums in sums:
            found = re.findall(r"^([0-9a-f]{64})  (\S+)$", (EXP / folder / sums).read_text(), re.M)
            self.assertTrue(found)
            for sha, name in found:
                if name.startswith("asktool/"):   # made by make_ask.py: the next test
                    continue
                data = (EXP / folder / name).read_bytes()
                if name.endswith(".py"):   # the line that tools/existing_tool.py wants was put on top after the freeze
                    first, _, data = data.partition(b"\n")
                    self.assertTrue(first.startswith(b"# Existing tool: "), name)
                self.assertEqual(hashlib.sha256(data).hexdigest(), sha, name)

    def test_make_ask_makes_the_client_test_that_ran(self):
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(os.environ, {"HOME": d}):
            there = Path("Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck")
            there.mkdir(parents=True)
            (there / "envcheck").symlink_to(EXP / "harness/envcheck-960fdc44")
            Path("asktool").mkdir()
            runpy.run_path(str(EXP / "harness/make_ask.py"))
            found = re.findall(r"^([0-9a-f]{64})  (asktool/\S+)$", (EXP / "harness/SCRIPTS-3.sha256").read_text(), re.M)
            self.assertEqual({n: hashlib.sha256(Path(n).read_bytes()).hexdigest() for _, n in found}, {n: sha for sha, n in found})
            self.assertEqual(len(found), 2)

    def test_the_page_says_what_the_mechanism_runs_gave(self):
        rows = [{"rule": r["rule"], "calls": P.judged(r)} for r in MECHANISM]
        forms = X.shown(rows)
        n = sum(r["rule"] in forms for r in rows)
        self.assertEqual((len(rows), len(forms), n), (33, 9, 27))
        other = [P.judged(r)["python3"] for r in MODES if r["case"].startswith("python3 allowed")]
        self.assertEqual(other, ["reached"] * 9)
        self.assertEqual({"mode=default" in why for r in MECHANISM for _, why in r["calls"] if "DID NOT RUN" in why}, {True})   # Manual mode
        for said in ("Manual mode", "auto mode", f"{n} of {n} runs", f"{len(other)} of {len(other)} runs"):
            self.assertIn(said, " ".join((EXP / "README.md").read_text().split()))

    def test_no_raw_data(self):
        names = {f.name for f in EXP.rglob("*")}
        self.assertEqual(names & {"raw", "files.jsonl", "list.tsv", "sample.jsonl", "runs.jsonl", "box.jsonl", "runs-box.jsonl", "runs-ask.jsonl"}, set())

    @unittest.skipUnless((RESULTS / "summary.json").exists(), "no results yet")
    def test_the_results_and_the_page_belong_together(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(P.main([]), 0)
        self.assertNotIn("[N]", (EXP / "README.md").read_text())

    def test_no_property_of_fewer_than_five_files_is_named(self):
        summary, rows = json.loads((RESULTS / "summary.json").read_text()), [json.loads(x) for x in (RESULTS / "rows.jsonl").read_text().splitlines()]
        self.assertEqual((P.FEW, P.small({k: summary[k] for k in P.STRANGERS})), (5, []))
        self.assertEqual([r for r in rows if r["repositories"] < P.FEW and r["could not test"] not in (None, "another reason")], [])
        counted = re.search(r"^## What I counted$(.*?)^## ", (EXP / "README.md").read_text(), re.M | re.S)[1]
        numbers = [int(n.replace(",", "")) for n in re.findall(r"\| (\d[\d,]*)[^|]*\|$", counted, re.M)]
        self.assertGreater(len(numbers), 8)
        self.assertGreaterEqual(min(numbers), P.FEW)


if __name__ == "__main__":
    unittest.main()
