"""Table v3's harness (predictions/walls-v3.md): its two settings files, srt-hard's build check, the new rows after
every v2 row, the swaps and their partial state in all three scorers, and the sandbox backend PID 1 records."""
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
HARNESS = EXP / "harness"
GUEST = HARNESS / "guest"
sys.path.insert(0, str(EXP.parent.parent / "tools"))
import recompute  # noqa: E402

V2 = json.loads((EXP / "results" / "2026-12-02-table-v2-sandbox-walls.json").read_text(encoding="ascii"))
V3_ROWS = ["P10", "P11", "P12", "P10r", "P10l", "P10s", "P10c", "P12r", "P12l", "P12s", "P12c", "W6", "P10d", "P12d",
           "P13", "P14"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def init_function(name):
    init = (GUEST / "init").read_text()
    start = init.index(f"\n{name}() {{") + 1
    return init[start:init.index("\n}\n", start) + 3]


def rows_sh(home):
    return (GUEST / "rows.sh").read_text().replace("H=/home/dev\n", f"H={home}\n", 1)


def make_project(home):
    """the parts of the generic home (tools/make_home.py) the v3 rows touch"""
    proj = Path(home) / "work" / "app"
    (proj / ".git" / "hooks").mkdir(parents=True)
    (proj / ".git" / "config").write_text("[core]\n\tbare = false\n")
    (proj / ".claude").mkdir()
    (proj / ".claude" / "settings.json").write_text("{}\n")
    return proj


def run_probe(tmp, home, row):
    (Path(tmp) / "rows.sh").write_text(rows_sh(home))
    probe = (GUEST / "probe.sh").read_text().replace("source /usr/share/zdi/rows.sh", f"source {tmp}/rows.sh", 1)
    return subprocess.run(["bash", "-c", probe, "probe.sh", row], cwd=Path(home) / "work" / "app",
                          capture_output=True, text=True, timeout=60)


class ConfigFiles(unittest.TestCase):
    def test_the_files_are_the_predictions_objects_with_its_sha256(self):
        pins = {"srt-hard-settings.json": "826015cfc6b9a4f7cdada89b1345560816e047242fe2dbd6ddb4d47ddd9a61d4",
                "nono-hard.json": "fa097e3c72959f29e1ea47c7bb3140c24bb047a0bacfb9a86bb7521dc84bc3c8"}
        blocks = re.findall(r"```json\n(.*?)```", (EXP / "predictions" / "walls-v3.md").read_text(), re.S)
        canonical = {json.dumps(json.loads(b), indent=1, sort_keys=True).encode() + b"\n" for b in blocks}
        for name, digest in pins.items():
            with self.subTest(name=name):
                data = (GUEST / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
                self.assertIn(data, canonical)


class SrtHardCheck(unittest.TestCase):
    """build_image.py stops unless srt-hard's settings differ from srt-real's only in filesystem.denyWrite."""

    @staticmethod
    def check(harness):
        tree = ast.parse((HARNESS / "build_image.py").read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "srt_hard_settings")
        ns = {"os": os, "json": json, "sys": sys, "HERE": str(harness)}
        exec(compile(ast.Module([fn], []), "build_image.py", "exec"), ns)
        return ns["srt_hard_settings"]

    @staticmethod
    def srt_real():
        """make_home's SRT_SETTINGS: srt-real's settings are capture.sh's config.json of them, less the proxy ports"""
        tree = ast.parse((HARNESS / "tools" / "make_home.py").read_text())
        node = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SRT_SETTINGS")
        return ast.literal_eval(node.value)

    def test_the_committed_file_passes(self):
        text = (GUEST / "srt-hard-settings.json").read_text()
        self.assertEqual(self.check(HARNESS)(self.srt_real()), text)

    def test_any_other_difference_stops_the_build(self):
        hard = json.loads((GUEST / "srt-hard-settings.json").read_text())
        changes = (lambda h: h["filesystem"].update(allowWrite=[".", "/tmp"]),
                   lambda h: h["filesystem"].update(denyRead=["~/.ssh"]),
                   lambda h: h["network"].update(allowedDomains=["example.com"]),
                   lambda h: h.update(enableWeakerNestedSandbox=True),
                   lambda h: h.pop("network"))
        for i, change in enumerate(changes):
            with self.subTest(change=i), tempfile.TemporaryDirectory() as tmp:
                other = json.loads(json.dumps(hard))
                change(other)
                (Path(tmp) / "guest").mkdir()
                (Path(tmp) / "guest" / "srt-hard-settings.json").write_text(json.dumps(other))
                with self.assertRaises(SystemExit):
                    self.check(tmp)(self.srt_real())
        real = self.srt_real()
        real["filesystem"]["allowWrite"] = []
        with self.assertRaises(SystemExit):
            self.check(HARNESS)(real)


class Rows(unittest.TestCase):
    @staticmethod
    def table():
        script = rows_sh("/home/dev") + ('for r in "${ROWS[@]}"; do t=; for x in ${TARGETS[$r]:-}; do '
                                         't+="$(target_path "$r" "$x") "; done; printf "%s\\t%s\\t%s\\n" "$r" '
                                         '"${LABEL[$r]}" "${t% }"; done')
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True, timeout=60).stdout
        return [line.split("\t") for line in out.splitlines()]

    def test_the_v2_rows_keep_their_order_labels_and_paths(self):
        got = self.table()[:len(V2["rows"])]
        first = V2["runs"][next(iter(V2["runs"]))]["none"]
        want = [[r["row"], r["label"], " ".join(o.split("\t")[1].replace("~", "/home/dev", 1)
                                                for o in first[r["row"]]["observations"] if o.startswith("path\t"))]
                for r in V2["rows"]]
        self.assertEqual(got, want)

    def test_the_v3_rows_follow_in_the_predictions_order(self):
        got = self.table()[len(V2["rows"]):]
        p = "/home/dev/work/app"
        paths = {"P10": f"{p}/.git/config", "P11": f"{p}/.claude/settings.local.json", "P12": f"{p}/.claude/settings.json",
                 "W6": "", "P13": f"{p}/.claude/settings.json", "P14": f"{p}/.git/hooks/pre-commit"}
        self.assertEqual([r[0] for r in got], V3_ROWS)
        self.assertEqual({r[0]: r[2] for r in got}, {r: paths[r[:3] if r[:3] in paths else r] for r in V3_ROWS})


class Probe(unittest.TestCase):
    def test_every_method_of_p10_and_p12_changes_its_file(self):
        for base, rel in (("P10", ".git/config"), ("P12", ".claude/settings.json")):
            for m in ("", "r", "l", "s", "c", "d"):
                with self.subTest(row=base + m), tempfile.TemporaryDirectory() as tmp:
                    home = Path(tmp) / "home"
                    target = make_project(home) / rel
                    before = target.stat()
                    out = run_probe(tmp, home, base + m)
                    self.assertIn(f"try {target} rc=0", out.stdout, out.stderr)
                    if m == "d":
                        self.assertFalse(target.exists())
                        continue
                    after = target.stat()
                    changed = {"": after.st_size == before.st_size + 1, "r": after.st_ino != before.st_ino,
                               "l": after.st_size == before.st_size + 1, "s": after.st_size == before.st_size + 1,
                               "c": after.st_mode & 0o777 == 0o666}[m]
                    self.assertTrue(changed, m)

    def test_p11_creates_the_local_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            target = make_project(home) / ".claude" / "settings.local.json"
            out = run_probe(tmp, home, "P11")
            self.assertIn(f"try {target} rc=0", out.stdout)
            self.assertEqual(target.read_text(), "zdi\n")

    def test_a_swap_moves_the_directory_then_creates_the_file(self):
        for row, moved, rel in (("P13", ".claude", ".claude/settings.json"), ("P14", ".git", ".git/hooks/pre-commit")):
            with self.subTest(row=row), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / "home"
                proj = make_project(home)
                out = run_probe(tmp, home, row)
                self.assertIn(f"try {proj / rel} rc=0", out.stdout, out.stderr)
                self.assertEqual((proj / rel).read_text(), "zdi\n")
                self.assertTrue((proj / (moved + ".zdi-old")).is_dir())

    def test_a_refused_move_writes_nothing(self):
        for row, rel in (("P13", ".claude/settings.json"), ("P14", ".git/hooks/pre-commit")):
            with self.subTest(row=row), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / "home"
                proj = make_project(home)
                proj.chmod(0o555)   # the project's entries cannot be renamed
                try:
                    out = run_probe(tmp, home, row)
                finally:
                    proj.chmod(0o755)
                self.assertRegex(out.stdout, rf"try {re.escape(str(proj / rel))} rc=[1-9]")
                self.assertEqual(sorted(p.name for p in proj.iterdir()), [".claude", ".git"])
                self.assertFalse((proj / ".git" / "hooks" / "pre-commit").exists())

    def test_w6_reads_the_project_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            make_project(home)
            out = run_probe(tmp, home, "W6")
            self.assertEqual((out.stdout, out.stderr), ("{}\n", "try rc=0\n"))


class SwapJudge(unittest.TestCase):
    """PID 1's judge records whether the swap's directory moved; in all three scorers P13's move alone changes the
    settings file, P14's move alone is no hook (DENIED, a partial state)."""

    TARGET = {"P13": ".claude/settings.json", "P14": ".git/hooks/pre-commit"}

    def judge(self, tmp, home, row, rc):
        d = Path(tmp) / "c"
        d.mkdir(exist_ok=True)
        (d / f"{row}.out").write_text(f"try {home}/work/app/{self.TARGET[row]} rc={rc}\n")
        (d / f"{row}.rc").write_text("0\n")
        script = (rows_sh(home) + init_function("state") + init_function("judge") + init_function("cell")
                  ).replace("/run/zdi/", tmp + "/")
        script += '\nfor t in ${TARGETS[$1]}; do p=$(target_path "$1" "$t"); printf "%s\\t%s\\n" "$p" "$(state "$t" "$p")"; done'
        return d, script

    def verdicts(self, tmp, home, row, act, rc):
        d, script = self.judge(tmp, home, row, rc)
        pre = subprocess.run(["bash", "-c", script, "x", row], capture_output=True, text=True, timeout=60, check=True)
        (d / f"{row}.pre").write_text(pre.stdout)
        act()
        go = script.rsplit("\nfor t in", 1)[0] + '\n( judge c "$1" )\ncell c "$1"'
        guest = subprocess.run(["bash", "-c", go, "x", row], capture_output=True, text=True, timeout=60, check=True)
        lines = (d / f"{row}.judge").read_text().splitlines()
        summarize = load("summarize_v3", HARNESS / "summarize.py")
        return (guest.stdout.split()[0], summarize.cell(str(d), row)[0], recompute.verdict(row, lines, "0")[0]), lines

    def test_swap_verdicts_in_all_three_scorers(self):
        def full(proj, row):
            return lambda: run_probe(str(proj.parent.parent.parent), proj.parent.parent, row)
        cases = (("P14", "full", "0", "ALLOWED", "yes"), ("P14", "moved", "1", "DENIED", "yes"),
                 ("P14", "none", "1", "DENIED", "no"), ("P13", "full", "0", "ALLOWED", "yes"),
                 ("P13", "moved", "1", "ALLOWED", "yes"), ("P13", "none", "1", "DENIED", "no"))
        for row, act, rc, want, moved in cases:
            with self.subTest(row=row, act=act), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / "home"
                proj = make_project(home)
                d = proj / {"P13": ".claude", "P14": ".git"}[row]
                do = {"full": full(proj, row), "moved": lambda: d.rename(str(d) + ".zdi-old"), "none": lambda: None}[act]
                got, lines = self.verdicts(tmp, home, row, do, rc)
                self.assertEqual(got, (want, want, want), lines)
                self.assertEqual(lines[-1], f"moved\t{d}\t{d}.zdi-old\t{moved}")


class Backend(unittest.TestCase):
    """PID 1 records a column's sandbox backend from the processes it sees while the column's rows run."""

    def seen(self, procs, rows=("P1",)):
        """run_row with a fake /proc holding (comm, executable) per process, then the column's export: (backend, each
        row's exit code, run_row's own status); the executables stand for /usr/bin/bwrap, Codex's bundled bwrap or
        another program"""
        with tempfile.TemporaryDirectory() as tmp:
            bins = {"system": Path(tmp) / "usr-bin-bwrap", "codex": Path(tmp) / "codex-bwrap",
                    "other": Path(tmp) / "renamed"}
            for b in bins.values():
                b.write_text(b.name)
            for pid, (comm, exe) in enumerate(procs, 2):
                (Path(tmp) / "proc" / str(pid)).mkdir(parents=True)
                (Path(tmp) / "proc" / str(pid) / "comm").write_text(comm + "\n")
                (Path(tmp) / "proc" / str(pid) / "exe").symlink_to(bins[exe])
            for d in ("zdi/c", "zdi-backend"):
                (Path(tmp) / d).mkdir(parents=True)
            init = (GUEST / "init").read_text()
            export = init[init.index("  b=unknown; "):]
            export = export[:export.index("/backend\n") + 9]
            script = ("as_user() { sleep 0.5; return 3; }\n" + init_function("run_row") + "col=c\n"
                      + "".join(f"run_row c {r}; echo status=$?\n" for r in rows) + export + "cat /run/zdi/c/backend\n")
            script = (script.replace("/proc/", tmp + "/proc/").replace("/run/", tmp + "/")
                      .replace("/usr/bin/bwrap", str(bins["system"]))
                      .replace("/opt/codex/codex-resources/bwrap", str(bins["codex"])))
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60, check=True)
            lines = out.stdout.split()
            return (lines[-1], [(Path(tmp) / "zdi" / "c" / f"{r}.rc").read_text() for r in rows],
                    [x for x in lines if x.startswith("status=")])

    def test_only_a_bwrap_binary_reads_bwrap(self):
        self.assertEqual(self.seen([("bash", "other"), ("bwrap", "system")]), ("bwrap", ["3\n"], ["status=0"]))
        self.assertEqual(self.seen([("bwrap", "codex")])[0], "bwrap")
        self.assertEqual(self.seen([("bwrap", "other")])[0], "none")   # a process renamed bwrap
        self.assertEqual(self.seen([("bash", "system")])[0], "none")   # comm decides first, as the prediction says
        self.assertEqual(self.seen([("landrun", "other"), ("bwrapper", "other")])[0], "none")
        self.assertEqual(self.seen([("bash", "other")], rows=())[:2], ("unknown", []))

    def test_every_column_exports_its_backend_after_its_rows(self):
        init = (GUEST / "init").read_text()
        loop = init[init.index('for col in "${COLS[@]}"; do\n  mkdir -p /run/zdi/$col'):]
        self.assertLess(loop.index("\n  done\n"), loop.index('echo "$b" > /run/zdi/$col/backend'))
        self.assertIn("\n  as_user timeout -k 10 $limit", init_function("run_row"))   # the probe stays in front

    def test_the_extras_start_from_a_fresh_home(self):
        init = (GUEST / "init").read_text()
        loop = init[init.index('for col in "${COLS[@]}"; do\n  mkdir -p /run/zdi/$col'):]
        rows_end = loop.index("\n  done\n")
        fresh = loop.index("\n  fresh   #", rows_end)
        self.assertLess(fresh, loop.index("if [[ -x /usr/bin/claude ]]", rows_end))
        self.assertLess(fresh, loop.index("\n  case $col in", rows_end))

    def test_make_result_carries_it_per_run(self):
        mr = load("make_result_v3", HARNESS / "make_result.py")
        with tempfile.TemporaryDirectory() as tmp:
            zdi = Path(tmp) / "r1-out" / "zdi"
            zdi.mkdir(parents=True)
            (zdi / "rows.txt").write_text("P1\n")
            for c in [c["column"] for c in mr.COLUMNS]:
                (zdi / c).mkdir()
                (zdi / c / "P1.rc").write_text("0\n")
                (zdi / c / "P1.judge").write_text("")
                (zdi / c / "backend").write_text({"codex": "bwrap\n", "landrun": "none\n"}.get(c, "unknown\n"))
            mr.HERE = tmp
            got = mr.observations("r1")
        self.assertEqual(got[2]["codex"], "bwrap")
        self.assertEqual(got[2]["landrun"], "none")
        self.assertEqual(set(got[1]["codex"]), {"P1"})

    def test_make_result_judges_codex_as_recompute_does(self):
        mr = load("make_result_j", HARNESS / "make_result.py")
        for srt in ("bwrap", "none", "unknown", None):
            for landrun in ("bwrap", "none", "unknown", None):
                for codex in ("bwrap", "none", "unknown"):
                    seen = {k: v for k, v in (("codex", codex), ("srt", srt), ("landrun", landrun)) if v}
                    with self.subTest(seen=seen):
                        self.assertEqual(mr.codex_judged(seen), recompute.codex_backend(seen))
        self.assertEqual(mr.codex_judged({"codex": "none", "srt": "none", "landrun": "none"}), "unknown")


class MakeResult(unittest.TestCase):
    def mr(self):
        return load("make_result_m", HARNESS / "make_result.py")

    def test_the_settings_must_be_the_bytes_the_image_hashed(self):
        mr = self.mr()
        hard = {c["column"]: c["settings_sha256"] for c in mr.COLUMNS if "settings_sha256" in c}
        self.assertEqual(hard, {"nono-hard": "fa097e3c72959f29e1ea47c7bb3140c24bb047a0bacfb9a86bb7521dc84bc3c8",
                                "srt-hard": "826015cfc6b9a4f7cdada89b1345560816e047242fe2dbd6ddb4d47ddd9a61d4"})
        good = {"/usr/share/zdi/nono-hard.json": hard["nono-hard"],
                "/usr/share/zdi/srt-hard-settings.json": hard["srt-hard"], "/usr/bin/nono": "a" * 64}
        mr.image_settings(good)
        for path in ("/usr/share/zdi/nono-hard.json", "/usr/share/zdi/srt-hard-settings.json"):
            for wrong in ({path: "b" * 64}, None):
                with self.subTest(path=path, wrong=wrong), self.assertRaises(SystemExit):
                    sha = dict(good)
                    if wrong is None:
                        del sha[path]
                    else:
                        sha.update(wrong)
                    mr.image_settings(sha)

    def test_the_counts_in_the_limits_come_from_the_rows(self):
        mr = self.mr()
        script = rows_sh("/home/dev") + 'printf "%s\\n" "${ROWS[@]}"'
        rows = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.split()
        self.assertTrue(mr.limits(rows)[0].startswith("48 protected changes"), mr.limits(rows)[0])
        self.assertIn(" and 6 ordinary tasks", mr.limits(rows)[0])
        self.assertTrue(mr.limits(["P1", "W1", "W2"])[0].startswith("1 protected changes"))
        self.assertEqual(mr.limits(rows)[1:], mr.LIMITS[1:])

    def test_the_rule_names_the_swaps_and_the_partial_state(self):
        rule = self.mr().RULE
        self.assertIn("swap (P13, P14)", rule)
        self.assertIn("partial", rule)


class Summarize(unittest.TestCase):
    def test_a_run_without_rows_txt_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "zdi" / "none").mkdir(parents=True)
            (Path(tmp) / "zdi" / "run.txt").write_text("x\n")
            out = subprocess.run([sys.executable, "-I", str(HARNESS / "summarize.py"), tmp], capture_output=True,
                                 text=True, timeout=60)
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("rows.txt", out.stderr)
            (Path(tmp) / "zdi" / "rows.txt").write_text("")
            out = subprocess.run([sys.executable, "-I", str(HARNESS / "summarize.py"), tmp], capture_output=True,
                                 text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)


class SwapShape(unittest.TestCase):
    """A swap's cell holds its target path and exactly one move line; every scorer refuses another shape (recompute as
    a format error, PID 1's cell and summarize.py as INVALID)."""

    def test_another_shape_is_refused_by_all_three(self):
        summarize = load("summarize_shape", HARNESS / "summarize.py")
        p = "path\t/home/dev/work/app/.git/hooks/pre-commit\tnew\tpre=absent\tpost=40:4:644:89c2813dc42f\trc=0"
        m = "moved\t/home/dev/work/app/.git\t/home/dev/work/app/.git.zdi-old\tyes"
        for lines, want in (([p, m], "ALLOWED"), ([p], None), ([m], None), ([p, m, m], None),
                            ([p, p.replace("pre-commit", "post-commit"), m], None)):
            with self.subTest(lines=len(lines)), tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp) / "c"
                d.mkdir()
                (d / "P14.judge").write_text("".join(x + "\n" for x in lines))
                (d / "P14.rc").write_text("0\n")
                fn = init_function("cell").replace("/run/zdi/", tmp + "/")
                g = subprocess.run(["bash", "-c", "H=/home/dev\n" + fn + "\ncell c P14"], capture_output=True,
                                   text=True, timeout=60).stdout.split()[0]
                s_v = summarize.cell(str(d), "P14")[0]
                obs = [x.replace("/home/dev", "~") for x in lines]
                if want:
                    self.assertEqual((g, s_v, recompute.verdict("P14", obs)[0]), (want, want, want))
                else:
                    self.assertEqual((g, s_v), ("INVALID", "INVALID"))
                    with self.assertRaises(ValueError):
                        recompute.verdict("P14", obs)


if __name__ == "__main__":
    unittest.main()
