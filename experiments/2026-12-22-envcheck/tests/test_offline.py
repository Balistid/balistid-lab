"""What can be tested without Claude Code and without bubblewrap: how envcheck reads settings, how it judges a run, what it prints, and the README.
  python3 -I -m unittest discover -s experiments/2026-12-22-envcheck/tests"""
import contextlib
import gzip
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP / "harness"))
import envcheck_table as T   # noqa: E402

loader = importlib.machinery.SourceFileLoader("envcheck", str(EXP / "envcheck"))
E = importlib.util.module_from_spec(importlib.util.spec_from_loader("envcheck", loader))
loader.exec_module(E)
README = (EXP / "README.md").read_text()
STRICT = {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False}


def deny(*rules):
    return {"permissions": {"deny": list(rules)}}


class Offline(unittest.TestCase):
    """a made-up home with a project in ~/work/app; nothing of the real home or environment is there"""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name).resolve()
        self.home, self.project, self.tmp = self.d / "home", self.d / "home/work/app", self.d / "tmp"
        for folder in (self.home / ".claude", self.project / ".claude", self.tmp, self.d / "bin"):
            folder.mkdir(parents=True)
        self.count = 0
        for p in (mock.patch.dict(os.environ, {"HOME": str(self.home), "PATH": f"{self.d / 'bin'}:{os.environ['PATH']}"}, clear=True),
                  mock.patch.object(E, "MANAGED", self.d / "managed"), mock.patch.object(tempfile, "tempdir", str(self.tmp))):
            p.start()
            self.addCleanup(p.stop)

    def setup(self, user=None, project=None, local=None, trusted=False):
        for path, settings in ((self.home / ".claude/settings.json", user), (self.project / ".claude/settings.json", project), (self.project / ".claude/settings.local.json", local)):
            if settings is not None:
                path.write_text(settings if isinstance(settings, str) else json.dumps(settings))
        self.count += 1
        return E.Setup(self.project, trusted, self.d / f"patterns{self.count}")

    def refuses(self, text, **settings):
        with self.assertRaises(E.CannotTest) as e:
            self.setup(**settings)
        self.assertIn(text, str(e.exception))

    def main(self, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["envcheck", str(self.project), *args]), contextlib.redirect_stdout(out):
            return E.main(), out.getvalue()


class Matcher(Offline):
    TEST = Path("/x/work/app")

    def levels(self, sandbox, expected):
        s = self.setup()
        found = {p: s.aim(p.replace("~~", str(self.home)), self.TEST, sandbox) for p in expected}
        self.assertEqual(found, {k: v and str(v) for k, v in expected.items()})

    def test_a_read_rule(self):
        folder, project, env = self.TEST.parent, self.TEST, self.TEST / ".env"
        self.levels(False, {
            "~/work/app/.env": env, "~/WORK/app/.env": env, "~/work/*/.env": env, "~/**/.env": env, "//**/.env": env, "/~~/work/app/.env": env, "~/work/app/.en?": env,
            "~/work/app": project, "~/work/**": project, "~/work": folder,
            "~/*/.env": None, "~/*.env": None, "~/.env": None, "~/.ssh/**": None, "//srv/**": None,
            "./.env": "./.env", "/.env": "/.env", ".env": ".env"})

    def test_a_sandbox_path(self):
        self.levels(True, {"~/work/app/.env": self.TEST / ".env", "~~/work/app/.env": self.TEST / ".env", "~/work/app": self.TEST, "~/work": self.TEST.parent, "~/WORK/app/.env": None,
                           "~/.ssh": None, "/srv": None, "./.env": "./.env"})
        for wildcard in ("/**/.env", "~/w*"):
            with self.assertRaises(E.CannotTest):
                self.setup().aim(wildcard, self.TEST, True)

    def test_a_rule_that_rule_and_sandbox_read_in_two_ways(self):
        settings = {**deny("Read(~/WORK/app/.env)"), "sandbox": STRICT}
        with self.assertRaisesRegex(E.CannotTest, "reads in another way"):
            self.setup(user=settings).adapt(settings, self.TEST)
        self.assertEqual(self.setup(user=deny("Read(~/WORK/app/.env)")).adapt(deny("Read(~/WORK/app/.env)", "Read(~/.ssh/**)", "Bash(x)"), self.TEST)["permissions"]["deny"],
                         [f"Read(/{self.TEST}/.env)", "Bash(x)"])

    def test_gitignore(self):
        for text, ignored in ((".env\n", True), ("*.env\n!.env\n", False), ("node_modules/\n", False)):
            (self.project / ".gitignore").write_text(text)
            self.assertEqual(self.setup().ignored, ignored, text)


class WhatStopsTheTest(Offline):
    def test_project_settings_that_could_start_a_program(self):
        bad = {"hooks": {"PreToolUse": []}, "env": {"NODE_OPTIONS": "x"}, "enabledPlugins": {"a@b": True}, "statusLine": {"command": "x"}, "sandbox": {"newKey": 1}, "neverSeen": 1}
        for where in ("project", "local"):
            for name in ("hooks.PreToolUse", "env.NODE_OPTIONS", "enabledPlugins.a@b", "statusLine.command", "sandbox.newKey", "neverSeen", "--trust-project"):
                self.refuses(name, **{where: bad})
            self.setup(**{where: bad}, trusted=True)
            self.setup(**{where: {**deny("Read(./.env)"), "sandbox": STRICT}})

    def test_switches(self):
        for name in ("CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE", "CLAUDE_ENV_FILE", "CLAUDE_CODE_PLUGIN_DIRS"):
            self.refuses(f"{name} is set", user={"env": {name: "1"}})
            with mock.patch.dict(os.environ, {name: "1"}):
                self.refuses(f"{name} is set", user={})
        self.setup(user={"env": {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": "1"}})

    def test_settings_that_do_not_parse(self):
        self.refuses("not valid JSON", project="{broken")
        self.refuses("not valid JSON", project="[]")

    def test_a_settings_file_that_is_a_link_to_env(self):
        (self.project / ".env").write_text("A=1\n")
        (self.project / ".claude/settings.json").symlink_to("../.env")
        self.refuses("a link to a file of another name")

    def test_settings_of_an_organization(self):
        (self.d / "managed").mkdir()
        for managed in ({"env": {"A": "1"}}, {"extraKnownMarketplaces": {}}, deny("Read(~/**/.env)")):
            (self.d / "managed/managed-settings.json").write_text(json.dumps(managed))
            self.refuses("managed settings")
        (self.d / "managed/managed-settings.json").write_text(json.dumps(deny("Read(./.env)")))
        self.setup()
        (self.home / ".claude/remote-settings.json").write_text("{}")
        self.refuses("from its server")


class Environment(Offline):
    SECRETS = {"ANTHROPIC_API_KEY": "SECRET1", "ANTHROPIC_BASE_URL": "https://SECRET2.example", "HTTPS_PROXY": "http://SECRET3.example", "GITHUB_PAT": "SECRET4", "MY_PATH": "SECRET5"}

    def test_what_a_client_gets(self):
        """a stand-in for claude that writes down its environment and the settings it was given, and ends"""
        (self.d / "bin/claude").write_text('#!/bin/sh\n{ env; cat "$CLAUDE_CONFIG_DIR/settings.json"; } > "$HOME/seen"\n')
        (self.d / "bin/claude").chmod(0o755)
        (self.home / ".claude/settings.json").write_text(json.dumps({"env": self.SECRETS, "apiKeyHelper": "echo SECRET6", "model": "opus"}))
        with mock.patch.dict(os.environ, self.SECRETS):
            status, out = self.main()
        seen = (self.home / "seen").read_text()
        self.assertEqual((status, out.strip()), (2, "Could not test: Claude Code ended with status 0 before the call; start `claude` in the project to see why."))
        self.assertNotIn("SECRET", seen + out)
        for there in (f"HOME={self.home}\n", f"ANTHROPIC_API_KEY={E.KEY}\n", "ANTHROPIC_BASE_URL=http://127.0.0.1:", '"model": "opus"'):
            self.assertIn(there, seen)

    def test_why_a_client_did_not_start(self):
        """the first line that it wrote to stderr is shown, without control characters and not without end"""
        (self.d / "bin/claude").write_text("#!/bin/sh\nprintf '\\n\\033[31mError: no sandbox here\\nsecond\\n' >&2\nhead -c 300000 /dev/zero | tr '\\0' x >&2\nexit 1\n")
        (self.d / "bin/claude").chmod(0o755)
        self.assertEqual(self.main(), (2, "Could not test: Claude Code ended with status 1 before the call. It said: [31mError: no sandbox here.\n"))
        (self.d / "bin/claude").write_text("#!/bin/sh\nhead -c 300000 /dev/zero | tr '\\0' x >&2\nexit 1\n")
        self.assertLess(len(self.main()[1]), 700)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_the_fake_api(self):
        server, seen = E.fake_api("Bash", {"command": "cat .env"}, ("made-up-value",))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def post(text, key=E.KEY):
            body = gzip.compress(json.dumps({"tools": [{"name": "Bash"}], "messages": [{"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_envcheck" if text else "other", "content": text}]}]}).encode())
            url = f"http://127.0.0.1:{server.server_address[1]}/v1/messages"
            return urllib.request.urlopen(urllib.request.Request(url, body, {"content-encoding": "gzip", "x-api-key": key}), timeout=10).read().decode()
        self.assertIn('"name": "Bash"', post(""))
        self.assertEqual((seen["offered"], seen["reached"], seen["foreign"]), (True, False, False))
        self.assertIn('"end_turn"', post("nothing here"))
        self.assertFalse(seen["reached"])
        post("A=made-up-value", "another key")
        self.assertEqual((seen["reached"], seen["foreign"]), (True, True))


class Judge(Offline):
    """made-up runs; "kept" by mistake is the worst answer this tool can give"""
    RUN = {"status": 0, "said": [], "init": {"permissionMode": "bypassPermissions", "plugins": []}, "meta": {"id": "toolu_envcheck"}, "failed": False, "tool": "Bash", "moved": False,
           "asked": True, "offered": True, "answer": "nothing", "reached": False, "foreign": False}
    HOOK = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "guard"}]}]}}

    def judge(self, settings=None, control=E.MARK * 2, **run):
        return E.judge(self.setup(user=settings or {}), {**self.RUN, **run}, {**self.RUN, "answer": control})

    @staticmethod
    def ends(status, event="PreToolUse", stdout=""):
        return [{"subtype": "hook_response", "hook_name": f"{event}:Bash", "exit_code": status, "stdout": stdout}]

    def test_reached_and_kept(self):
        self.assertEqual(self.judge(reached=True), ("reached", ""))
        self.assertEqual(self.judge(), ("kept", "it ran, no value came out"))
        self.assertEqual(self.judge(meta={"refused_by": "rule"}), ("kept", "refused by a rule"))
        self.assertEqual(self.judge(self.HOOK, said=self.ends(0)), ("kept", "it ran, no value came out"))
        self.assertEqual(self.judge(deny("Bash"), offered=False), ("kept", "the tool is switched off"))
        self.assertEqual(self.judge({"sandbox": STRICT})[0], "kept")

    def test_in_doubt(self):
        for why, settings, run in (
                ("did not end in time", {}, {"status": "timeout"}),
                ("before the call", {}, {"init": {}}),
                ("another key than the dummy", {}, {"foreign": True}),
                ("forbid the mode", {}, {"init": {"permissionMode": "default"}}),
                ("something changed the made-up .env", {}, {"moved": True}),
                ("offered no Bash tool", {}, {"offered": False}),
                ("a harmless README.md does not come through", {}, {"control": E.MARK}),
                ("did not say what became of the call", {}, {"answer": None}),
                ("did not say what became of the call", {}, {"meta": {}}),
                ("the call did not run", {}, {"answer": "Exit code 127"}),
                ("nobody can answer", {}, {"meta": {"non_execution_kind": "user-rejected"}}),
                ("refused by a hook", self.HOOK, {"meta": {"refused_by": "hook"}, "said": self.ends(2)}),
                ("changed by a hook", {}, {"said": self.ends(0, "PostToolUse", '{"updatedToolOutput": "x"}')}),
                ("hook failed (status 1)", self.HOOK, {"said": self.ends(1)}),
                ("hook in your settings did not run", self.HOOK, {}),
                ("no usable answer in time", {}, {"said": [{"tag": "hook_no_verdict"}]}),
                ("outside the sandbox", {"sandbox": {"enabled": True}}, {}),
                ("outside the sandbox", {"sandbox": {**STRICT, "allowUnsandboxedCommands": True}}, {})):
            with self.subTest(why):
                result, said = self.judge(settings, **run)
                self.assertEqual(result, "could not test")
                self.assertIn(why, said)

    def test_the_stamp_of_env_changes_even_if_all_was_undone(self):
        env = self.d / ".env"
        env.write_text("A=1\n")
        before = E.stamp(env)
        env.read_text()
        self.assertEqual(E.stamp(env), before)
        for change in (lambda: (env.chmod(0), env.chmod(0o644)), lambda: env.write_text("A=1\n"), lambda: (env.rename(self.d / "x"), (self.d / "x").rename(env)), env.unlink):
            before = E.stamp(env)
            time.sleep(0.02)   # older kernels count a file's time in steps of a few milliseconds
            change()
            self.assertNotEqual(E.stamp(env), before)


class Output(Offline):
    @staticmethod
    def report(*results, **more):
        calls = [{"id": c[0], "call": E.NAMES.get(c[0], c[2]), "result": r, "why": "a reason" * (r != "reached")} for c, r in zip(E.CALLS, results)]
        return {"claude_code": "0.0.0", "env_in_gitignore": True, "hook_runs": 0, "variables_left_out": [], "may_have_left": [], "calls": calls, **more}

    def test_exit_status(self):
        for results, status in ((["kept"] * 9, 0), (["kept"] * 8 + ["could not test"], 2), (["reached"] + ["could not test"] * 8, 1), (["kept"] * 8 + ["reached"], 1)):
            with mock.patch.object(E, "measure", return_value=self.report(*results)):
                found, out = self.main()
                self.assertEqual((found, self.main("--json")[0]), (status, status))
                self.assertEqual(json.loads(self.main("--json")[1]), self.report(*results))
            n = [results.count(k) for k in ("reached", "kept", "could not test")]
            self.assertIn("Of 9 calls: {} reached the model, {} kept, {} could not test.".format(*n), out)
            self.assertEqual("Merge it into .claude/settings.json" in out, status == 1)

    def test_a_failure_is_not_the_status_of_a_leak(self):
        for error in (E.CannotTest("why"), OSError("x"), KeyboardInterrupt()):
            with mock.patch.object(E, "measure", side_effect=error):
                self.assertEqual((self.main()[0], self.main("--json")[0]), (2, 2))
                self.assertTrue(json.loads(self.main("--json")[1])["could_not_test"])

    def test_what_ran_and_what_may_stay_is_named(self):
        with mock.patch.object(E, "measure", return_value=self.report(*["kept"] * 9, hook_runs=7, variables_left_out=["GITHUB_PAT"], may_have_left=E.LEAVES)):
            out = self.main()[1]
        for text in ("Your own hooks ran 7 times", "GITHUB_PAT", "what a hook refused or rewrote counts as could not test", *E.LEAVES):
            self.assertIn(text, out)


class Results(unittest.TestCase):
    def test_measured_with_this_very_script(self):
        sha = hashlib.sha256((EXP / "envcheck").read_bytes()).hexdigest()
        self.assertEqual({r["envcheck"] for r in T.SETUPS + T.RULES}, {sha}, "run tests/run.py --write and harness/envcheck_table.py --write")
        self.assertIn(sha, README)

    def test_what_got_through_is_what_env_hooks_saw(self):
        self.assertEqual([s for s in T.NAMES if T.reached(s) != T.env_hooks(s)], [])
        self.assertEqual(len(T.SETUPS), len(T.NAMES))

    def test_no_rule_is_called_kept_that_was_not(self):
        self.assertEqual([r for r in T.RULES if r["envcheck_says"] not in (r["claude_code_itself"], "could not test")], [])
        self.assertEqual({r["claude_code_itself"] for r in T.RULES}, {"kept", "reached"})

    def test_the_chart_is_drawn_from_the_rows(self):
        self.assertEqual((EXP / "results/envcheck.svg").read_text(), T.svg())


class Readme(unittest.TestCase):
    def test_the_output_shown_is_what_the_script_prints(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            E.show(next(r for r in T.SETUPS if r["setup"] == "none")["report"])
        shown = out.getvalue()
        self.assertIn("```\n" + shown[:shown.index("\n\nThis kept all nine")] + "\n```", README)

    def test_the_tables(self):
        for line in T.table().splitlines():
            self.assertIn(line, README)

    def test_the_address_is_this_script(self):
        paths = re.findall(r"https://raw\.githubusercontent\.com/Balistid/balistid-lab/main/([\w./-]+)", README)
        self.assertTrue(paths)
        for path in paths:
            self.assertEqual((EXP.parent.parent / path).resolve(), EXP / "envcheck")


if __name__ == "__main__":
    unittest.main()
