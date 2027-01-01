"""The page against its data: python3 -I -m unittest discover -s experiments/2026-12-23-release-age/tests"""
import copy
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "harness"))
import run
import survey_numbers
import table

README = (HERE / "README.md").read_text()
DATA = table.cells()
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
REASONS = {
    "",
    "conditional npm upgrade",
    "container image other than node",
    "external action installs",
    "external reusable workflow",
    "external setup action",
    "local action not readable",
    "no install job in workflows, no version pin",
    "no package.json next to the setting (not an npm project: dotfiles, template, docs)",
    "no workflows, no version pin",
    "node-version expression not resolvable",
    "node-version-file expression not resolvable",
    "npm upgrade version not readable",
    "npx npm version not readable",
    "self-hosted or unlisted runner",
    "tool manager action without a readable Node version",
    "tool manager npm version not readable",
    "unparseable workflow",
    "version file missing or not fetched",
    "version file names no Node version",
    "version file not readable",
}


class Page(unittest.TestCase):
    def test_every_planned_cell_ran_three_times_and_its_runs_agree(self):
        self.assertEqual(sorted(DATA), sorted(run.plan()))
        for key, runs in DATA.items():
            if key[1] != "config-get":   # table.answers looks at these
                table.word(runs)

    def test_the_table_in_the_readme_is_made_from_the_runs(self):
        self.assertEqual(README.split(table.MARKS[0])[1].split(table.MARKS[1])[0], table.table(DATA))
        self.assertEqual((HERE / "results/npm.svg").read_text(), table.chart(DATA, table.node_npm()))

    def test_one_changed_run_changes_or_stops_the_table(self):
        shown = {c for _, commands in table.ROWS for c in commands}
        for key in DATA:
            if key[1] not in shown or key[0] in run.OLD + run.LATER or key[2] == "npm-line":   # these are in a sentence and have a test of their own
                continue
            data = copy.deepcopy(DATA)
            for r in data[key]:
                r["version"] = "1.0.0" if r["version"] == "1.1.0" else "1.1.0"
            try:
                self.assertNotEqual(table.table(data), table.table(DATA), key)
            except SystemExit:
                pass

    def test_the_sentences_on_old_npm_and_global_installs(self):
        for gate in ("project", "user", "command"):
            self.assertEqual(table.word(DATA["npm@10.9.9", "install", gate]), "**young**, no message")
            self.assertEqual(table.word(DATA["npm@11.9.0", "install", gate]), "**young**, says so")
        self.assertIn(re.match(r'npm warn Unknown project config "min-release-age"', DATA["npm@11.9.0", "install", "project"][0]["said"])[0], README)
        for tool in ("npm@11.21.3", "npm@12.2.3", "pnpm@12.30.1"):
            self.assertEqual([table.word(DATA[tool, "global", g]) for g in ("project", "user")], ["**young**, no message", "old version"])
        self.assertEqual({r["exit"] for t in table.COLUMNS["npm 11.21 and 12.2"] for g in ("project", "user", "command") for r in DATA[t, "audit-fix", g]}, {1})

    def test_the_sentences_on_the_warning_and_on_config_get(self):
        for tool, wanted in (("npm@11.0.0", "no message"), ("npm@11.1.0", "no message"), ("npm@11.2.0", "says so")):
            self.assertEqual(table.word(DATA[tool, "install", "project"]), "**young**, " + wanted)
        self.assertIn("11.0.0 and 11.1.0 said nothing, 11.2.0 and 11.9.0 warned", README)
        self.assertEqual(table.answers(DATA), dict.fromkeys(("10.9.9", "11.0.0", "11.1.0", "11.2.0", "11.9.0"), "7") | {"11.10.0": "null"})
        self.assertIn("10.9.9, 11.0.0, 11.1.0, 11.2.0 and 11.9.0 answer `7` and ignore it, and 11.10.0 answers `null`, with the line and without it", README)
        self.assertEqual([r["answer"] for r in DATA["npm@11.10.0", "config-get", "none"]], ["null"] * 3)
        data = copy.deepcopy(DATA)
        data["npm@11.2.0", "install", "project"] = data["npm@11.1.0", "install", "project"]
        self.assertRaises(SystemExit, table.chart, data, table.node_npm())

    def test_the_node_table(self):
        number = lambda text: tuple(map(int, text.split(".")))
        rows = [line.split("\t") for line in (HERE / "results/node-npm.tsv").read_text().splitlines()[1:]]
        for major in (20, 22, 24, 26):
            mine = [r for r in rows if number(r[0])[0] == major]
            new = [r for r in mine if number(r[2]) >= (11, 10, 0)]
            self.assertEqual(new, mine[len(mine) - len(new):])
            start = f"| {major} | {len(mine)} | {max((r[2] for r in mine), key=number)} | "
            end = "none |" if not new else "all |" if new == mine else f"{len(new)}, since {new[0][0]} ("
            self.assertIn(start + end, README)
            if new and new != mine:
                year, month, day = new[0][1].split("-")
                self.assertIn(f"since {new[0][0]} ({int(day)} {MONTHS[int(month) - 1]} {year}) |", README)
        self.assertIn(["22.24.0", "2026-12-07", "10.9.9"], rows)

    def test_the_line_for_npm_does_nothing_in_projects_of_other_tools(self):
        self.assertEqual({t: table.word(DATA[t, c, g]) for t, c, g in DATA if g == "npm-line"},
                         dict.fromkeys(("pnpm@12.30.1", "yarn@4.19.0", "bun@1.5.0"), "**young**, no message"))

    def test_the_settings_and_the_first_npm_in_the_text(self):
        knows = ".".join(map(str, table.KNOWS))
        for part in (f"npm older than {knows} ignores it", f"less than {knows}", f"npm {knows} or newer"):
            self.assertIn(part, README)
        used = (HERE / "harness/cell.py").read_text()
        for line in ("min-release-age=7", f"minimumReleaseAge: {7 * 24 * 60}", f"minimumReleaseAge = {7 * 24 * 60 * 60}", 'npmMinimalAgeGate: "7d"'):
            self.assertIn(line, used)
            self.assertIn(f"`{line}`", README)

    def test_the_row_in_the_register(self):
        row = next(x for x in (HERE.parent.parent / "RESEARCH.md").read_text().splitlines() if x.startswith("| 39 |"))
        numbers = survey_numbers.sentences(survey_numbers.rows("survey.csv"), survey_numbers.rows("readers.csv"))
        for part in (f"{len(DATA)} cells", numbers[1], "1,096 could not be", "279 of 332", "118 of 118"):
            self.assertIn(part, row)
        for part in ("697 of 2,203", "279 of the 332", "1,096 more", "decided 118 and agreed with the script in all"):
            self.assertTrue(any(part in n for n in numbers), part)

    def test_the_locked_files_are_unchanged(self):
        for line in (HERE / "predictions/LOCKED.sha256").read_text().splitlines():
            digest, name = line.split("  ")
            self.assertEqual(hashlib.sha256((HERE / "predictions" / name).read_bytes()).hexdigest(), digest)


class Survey(unittest.TestCase):
    def setUp(self):
        self.survey, self.readers = survey_numbers.rows("survey.csv"), survey_numbers.rows("readers.csv")

    def test_the_numbers_in_the_text_are_the_ones_in_the_data(self):
        text = " ".join(README.split())
        self.assertEqual([x for x in survey_numbers.sentences(self.survey, self.readers) if x not in text], [])

    def test_one_changed_row_changes_the_numbers(self):
        before = survey_numbers.sentences(self.survey, self.readers)
        seen = set()
        for i, r in enumerate(self.survey):
            if r["one_per_owner"] == "1" and r["class"] != "NOT NPM" and r["class"] not in seen:
                seen.add(r["class"])
                changed = [*self.survey[:i], {**r, "class": "APPLIES" if r["class"] != "APPLIES" else "SOME"}, *self.survey[i + 1:]]
                self.assertNotEqual(survey_numbers.sentences(changed, self.readers), before)
        self.assertEqual(seen, {"IGNORES", "SOME", "APPLIES", "UNKNOWN"})
        self.assertNotEqual(survey_numbers.sentences(self.survey, [{**self.readers[0], "reader": "APPLIES"}, *self.readers[1:]]), before)

    def test_the_data_hold_no_free_text(self):
        """a project's name could only hide in the last column, so every reason that stands there is listed here"""
        classes = {"IGNORES", "SOME", "APPLIES", "UNKNOWN", "NOT NPM"}
        allowed = {"one_per_owner": {"0", "1"}, "class": classes, "decided_from": {"", "workflow", "fallback"}, "ci_only": {"0", "1"}, "setting_only_in_subfolder": {"0", "1"},
                   "tool": {"", "pnpm", "yarn", "bun", "deno"}, "own_setting_too": {"", "yes", "no"}, "unknown_reason": REASONS}
        self.assertEqual({k: {r[k] for r in self.survey} - v for k, v in allowed.items()}, dict.fromkeys(allowed, set()))
        self.assertEqual(set(self.survey[0]), set(allowed))
        self.assertTrue(all(r["case"].isdigit() and {r["script"], r["reader"]} <= classes and len(r) == 3 for r in self.readers))

    def test_the_script_is_the_frozen_one(self):
        """but for its first line and the runner's home, written in two parts"""
        text = (HERE / "harness/survey/classify.py").read_text().split("\n", 1)[1]
        text = text.replace('"/home/" + "runner', '"/home/' + "runner").replace("  # in two parts: tools/host_data.py lets only /home/dev stand in a file", "")
        self.assertIn(hashlib.sha256(text.encode()).hexdigest() + "  classify.py", (HERE / "predictions/SURVEY-FREEZE.txt").read_text())


class OldVersions(unittest.TestCase):
    def test_the_pins_are_the_ones_in_the_table(self):
        pins = dict(line.split("\t") for line in (HERE / "results/pnpm-pins.tsv").read_text().splitlines()[1:])
        loose = int(pins.pop("not pinned"))
        exact = sum(map(int, pins.values()))
        old = sum(int(n) for v, n in pins.items() if tuple(map(int, v.split(".")[:2])) < (10, 16))
        for text in (f"{exact + loose} have it turned on", f"{exact} of them pin", f"{old} of these, {old / exact:.1%}".replace("%", " %"), f"other {loose} I"):
            self.assertIn(text, README)

    def test_the_section_says_what_the_runs_gave(self):
        rows = [line.split("\t") for line in (HERE / "results/old-versions.tsv").read_text().splitlines()[1:]]
        self.assertIn(f"all {len(rows)} cases", README)
        for tool, pin, engines, result, message in rows:
            old = (pin or tool) in ("pnpm@9.15.9", "pnpm@10.15.1")
            if engines and old:
                self.assertEqual((result, message), ("stops", "ERR_PNPM_UNSUPPORTED_ENGINE"), (tool, pin))
            elif tool == "@yarnpkg/cli-dist@4.9.4":
                self.assertEqual(result, "stops")
            else:
                self.assertEqual(result, "young" if old or tool.endswith("@1.2.23") else "old", (tool, pin))
            if not engines:
                self.assertIn(tool.rpartition("@")[2] if "corepack" not in tool else "Corepack", README)


if __name__ == "__main__":
    unittest.main()
