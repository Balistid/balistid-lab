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
sys.path.insert(0, str(EXP / "tests"))
import envcheck_table as T   # noqa: E402
import shapes   # noqa: E402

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
        for folder in (self.home / ".claude", self.project / ".claude", self.project / ".git", self.tmp, self.d / "bin"):
            folder.mkdir(parents=True)
        self.count = 0
        for p in (mock.patch.dict(os.environ, {"HOME": str(self.home), "PATH": f"{self.d / 'bin'}:{os.environ['PATH']}"}, clear=True),
                  mock.patch.object(E, "MANAGED", self.d / "managed"), mock.patch.object(tempfile, "tempdir", str(self.tmp))):
            p.start()
            self.addCleanup(p.stop)

    def setup(self, user=None, project=None, local=None, trusted=False, prompts=False):
        for path, settings in ((self.home / ".claude/settings.json", user), (self.project / ".claude/settings.json", project), (self.project / ".claude/settings.local.json", local)):
            if settings is not None:
                path.write_text(settings if isinstance(settings, str) else json.dumps(settings))
        self.count += 1
        return E.Setup(self.project, trusted, self.d / f"patterns{self.count}", prompts)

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
    RUN = {"status": 0, "said": [], "init": {"permissionMode": "bypassPermissions", "plugins": []}, "meta": {"id": "toolu_envcheck"}, "failed": False, "tool": "Bash", "name": "cat", "mode": "bypassPermissions", "moved": False,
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


class Measure(Offline):
    """the whole test with made-up runs, in which nothing gets through"""
    NOTE = 'a call or adds text only there is not covered by "kept"'

    def setUp(self):
        super().setUp()
        (self.d / "bin/claude").write_text("#!/bin/sh\n")
        (self.d / "bin/claude").chmod(0o755)

    def tools(self, settings, *args, reached=False, ran=True):
        """the tools named in the report's field, and whether the output has the line"""
        def run(setup, d, call, ignored, seconds):
            said = [{"subtype": "hook_response", "hook_name": f"{e}:{call[1]}", "exit_code": 0} for e in ("PreToolUse", "PostToolUse") if setup.matching(e, call[1]) and ran]
            return {**Judge.RUN, "said": said, "tool": call[1], "name": call[0], "answer": E.MARK * 2, "reached": reached, "init": {**Judge.RUN["init"], "plugins": [{"source": s} for s in setup.installed]}}
        (self.home / ".claude/settings.json").write_text(json.dumps(settings))
        with mock.patch.object(E, "run", run):
            report, out = json.loads(self.main("--json", *args)[1]), self.main(*args)[1]
        self.assertEqual(self.NOTE in out, "kept_does_not_cover_hooks_on" in report)
        return report.get("kept_does_not_cover_hooks_on")

    def test_kept_with_a_hook_on_the_tool_is_not_the_whole_answer(self):
        def pre(matcher, event="PreToolUse", **more):
            return {"hooks": {event: [{"matcher": matcher, "hooks": [{"type": "command", "command": "guard", **more}]}]}}
        for settings, tools in ((pre("Bash"), ["Bash"]), (pre("Read"), ["Read"]), (pre("*"), ["Bash", "Read"]), (pre("Bash", **{"if": "Bash(git *)"}), ["Bash"]),
                                (pre("Bash", "PostToolUse"), ["Bash"]), (pre("Read", "PostToolUseFailure"), ["Read"]), (pre("startup", "SessionStart"), ["SessionStart"]),
                                (pre("", "UserPromptSubmit"), ["UserPromptSubmit"]), (pre("", "Stop"), ["Stop"]), ({"hooks": {**pre("", "SessionStart")["hooks"], **pre("*")["hooks"]}}, ["Bash", "Read", "SessionStart"]),
                                ({}, None), (pre("Write"), None), (pre("", "Notification"), None), ({**pre("Bash"), "disableAllHooks": True}, None)):
            self.assertEqual(self.tools(settings), tools, settings)
        self.assertIsNone(self.tools(pre("Bash"), reached=True))
        self.assertIsNone(self.tools(pre("Bash"), ran=False))

    def test_the_same_with_a_hook_of_a_plugin(self):
        where = self.home / ".claude/plugins/guard"
        (where / ".claude-plugin").mkdir(parents=True)
        (where.parent / "installed_plugins.json").write_text(json.dumps({"plugins": {"guard@mk": [{"installPath": str(where)}]}}))
        on = {"enabledPlugins": {"guard@mk": True}}
        self.assertIsNone(self.tools(on))
        (where / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "guard", **Judge.HOOK}))
        self.assertEqual(self.tools(on), ["Bash", "Read"])   # what the manifest names is not read further
        (where / ".claude-plugin/plugin.json").write_text("{}")
        (where / "hooks").mkdir()
        (where / "hooks/hooks.json").write_text(json.dumps(Judge.HOOK))
        self.assertEqual(self.tools(on), ["Bash"])

    def test_settings_that_load_what_is_not_copied(self):
        for why, settings in (("start an agent, and envcheck does not copy it", {"agent": "helper"}), ("put mods in an order", {"prependPlugins": ["a@b"]}), ("put mods in an order", {"appendPlugins": ["a@b"]}),
                              ("switch on a plugin", {"enabledPlugins": {"guard@skills-dir": True}}), ("switch on a plugin", {"enabledPlugins": {"guard@synced": True}})):
            for args in ((), ("--prompts",)):
                (self.home / ".claude/settings.json").write_text(json.dumps(settings))
                status, out = self.main(*args)
                self.assertEqual((status, why in out), (2, True), (settings, out))
        self.assertIsNone(self.tools({"enabledPlugins": {"guard@skills-dir": False, "guard@synced": False}, "agent": ""}))
        for kind, name in (("project", "settings.json"), ("local", "settings.local.json")):
            self.refuses("start an agent", **{kind: {"agent": "helper"}}, trusted=True)
            (self.project / ".claude" / name).unlink()

    def test_folders_that_are_not_copied(self):
        for i, name in enumerate(("skills/guard/.claude-plugin", "plugins/synced/guard", "dev-mods/guard")):
            config = self.d / f"config{i}"
            with self.subTest(name), mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(config)}):
                (config / name).parent.mkdir(parents=True)
                E.Setup(self.project, False, self.d / f"free{i}")
                (config / name).mkdir()
                for prompts in (False, True):
                    with self.assertRaisesRegex(E.CannotTest, "envcheck does not copy"):
                        E.Setup(self.project, False, self.d / f"never{i}{prompts}", prompts)
                (config / "settings.json").write_text('{"disableAllHooks": true}')   # then neither a hook nor a mod runs
                E.Setup(self.project, False, self.d / f"off{i}")

    def test_a_skills_folder_in_the_project_is_named_and_not_opened(self):
        skills, note = self.project / ".claude/skills", "envcheck does not look into .claude/skills"
        with mock.patch.object(E, "run", lambda setup, d, call, *a: {**Judge.RUN, "tool": call[1], "name": call[0], "answer": E.MARK * 2}):
            self.assertNotIn(note, self.main()[1])
            skills.mkdir()
            skills.chmod(0)
            self.addCleanup(skills.chmod, 0o755)
            self.assertIn(note, self.main()[1])
            self.assertTrue(json.loads(self.main("--json")[1])["project_skills_not_looked_at"])
            skills.chmod(0o755)
            (skills / "plain").mkdir()
            self.assertNotIn(note, self.main()[1])
            (skills / "guard/.claude-plugin").mkdir(parents=True)
            for args in ((), ("--prompts",)):
                status, out = self.main(*args)
                self.assertEqual((status, ".claude/skills in this project holds a plugin" in out), (2, True), out)

    def test_hooks_are_off_only_if_no_file_says_otherwise(self):
        (self.home / ".claude/dev-mods/guard").mkdir(parents=True)
        off, on = {"disableAllHooks": True}, {"disableAllHooks": False}
        self.assertEqual(self.setup(user={**off, **Judge.HOOK}).hooks, [])
        for files in ({"user": off, "local": on}, {"user": on, "local": off}, {"user": {}, "project": on, "local": {}}):
            self.refuses("dev-mods in your Claude Code folder", trusted=True, **files)

    def test_a_wrong_type_for_which_the_whole_file_is_skipped(self):
        """envcheck leaves these keys out of its copy, and the copy would hold although the file does not"""
        for key, value in shapes.WRONG:
            for kind, name in (("user", "~/.claude/settings.json"), ("project", ".claude/settings.json"), ("local", ".claude/settings.local.json")):
                with self.subTest(key=key, value=value, file=name):
                    self.refuses(f"{key} in {name} has a wrong type or value. Claude Code skips the whole file then, and your rules in it do not hold", **{**dict.fromkeys(("user", "project", "local"), {}), kind: shapes.settings(key, value)})
        for key, value in shapes.RIGHT:
            self.setup(shapes.settings(key, value), {}, {}).adapt(shapes.settings(key, value), self.d / "copy")
        self.assertLessEqual(E.AWAY, {k for k, _ in shapes.WRONG + shapes.RIGHT})

    def test_what_a_left_out_entry_may_hide(self):
        part = shapes.settings("sandbox.credentials.files", [{**shapes.FILE, "extract": "("}])
        with self.assertRaisesRegex(E.CannotTest, "masks a part of a file"):
            self.setup(part).adapt(part, self.d / "copy")
        self.refuses("is not valid JSON", user='{"env": {"A": NaN}}')

    def test_no_wrong_type_ends_as_an_error_in_envcheck(self):
        for settings in ({"permissions": 5}, {"hooks": 5}, {"hooks": {"PreToolUse": 5}}, {"enabledPlugins": []}, *(shapes.settings(*x) for x in shapes.WRONG)):
            (self.home / ".claude/settings.json").write_text(json.dumps(settings))
            status, out = self.main()
            self.assertEqual(status, 2)
            self.assertNotIn("Error", out)

    def test_a_deny_rule_that_did_not_hold(self):
        note = "Claude Code may have skipped your settings file: run `claude -p hi` in this project and read the warning. That uses your own account."
        for rules, reached, there in ((["Read(./.env)"], True, True), ([f"Read(/{self.project}/.env)"], True, True), (["Read(**/.env*)"], True, True), (["Read(./.env)"], False, False),
                                      (["Read(./other)"], True, False), (["Read(~/.ssh/**)"], True, False), ([], True, False)):
            (self.home / ".claude/settings.json").write_text(json.dumps(deny(*rules)))
            with mock.patch.object(E, "run", lambda setup, d, call, *a: {**Judge.RUN, "tool": call[1], "name": call[0], "answer": E.MARK * 2, "reached": reached}):
                self.assertEqual((note in self.main()[1], json.loads(self.main("--json")[1]).get("deny_rule_did_not_hold", False)), (there, there), rules)

    def test_the_time_is_up_before_the_first_call(self):
        with mock.patch.object(E, "SECONDS", 0):
            self.assertEqual(self.main(), (2, "Could not test: out of time.\n"))
            self.assertEqual(self.main("--prompts"), (2, "Could not test: out of time.\n"))

    def test_a_rule_that_is_no_text(self):
        for rules in ({"deny": ["Read(./.env)", 5]}, {"ask": [None]}, {"deny": [["Read(./.env)"]]}):
            (self.home / ".claude/settings.json").write_text(json.dumps({"permissions": rules}))
            status, out = self.main()
            self.assertEqual(status, 2)
            self.assertIn("Claude Code may skip", out)


class Prompts(Offline):
    """--prompts: "would ask" by mistake is as bad as "kept" by mistake"""
    RUN = {**Judge.RUN, "mode": "default", "init": {"permissionMode": "default", "plugins": []}}
    ASKS = {"meta": {"id": "toolu_envcheck", "non_execution_kind": "user-rejected"}}

    @staticmethod
    def mode(name):
        return {"permissions": {"defaultMode": name}}

    def test_the_mode_a_session_starts_in(self):
        for user, project, local, mode in (
                (None, None, None, ("default", False)), ("manual", None, None, ("default", True)), ("acceptEdits", None, None, ("acceptEdits", True)),
                ("bypassPermissions", None, None, ("bypassPermissions", True)), ("acceptEdits", "dontAsk", None, ("dontAsk", True)), ("default", "dontAsk", "acceptEdits", ("acceptEdits", True)),
                (None, "auto", None, ("default", False)), (None, "bypassPermissions", None, ("default", False)), ("acceptEdits", "auto", None, ("acceptEdits", True))):
            s = self.setup(self.mode(user), self.mode(project), self.mode(local), prompts=True)
            self.assertEqual((s.mode, s.named), mode, (user, project, local))
            self.assertEqual(s.auto, not s.named and project != "bypassPermissions")
        off = {"disableAutoMode": "disable"}
        for user, named in ((off, False), ({"permissions": off}, False), ({**self.mode("auto"), **off}, True)):
            s = self.setup(user, {}, {}, prompts=True)
            self.assertEqual((s.mode, s.named, s.auto), ("default", named, False))
        for name in ("auto", "plan"):
            self.refuses(f"in {name} mode, where another model can decide", user=self.mode(name), prompts=True)
            self.setup(user=self.mode(name))

    def test_a_worktree_or_a_subfolder_keeps_what_was_allowed_elsewhere(self):
        self.setup(prompts=True)
        (self.project / ".git").rmdir()
        for path in (self.project / ".git", self.project.parent / ".git"):
            path.write_text("gitdir: elsewhere")
            self.refuses("the repository's main checkout", prompts=True)
            self.setup()
            path.unlink()

    def judge(self, settings=None, control=E.MARK * 2, prompts=True, **run):
        return E.judge(self.setup(user=settings or {}, prompts=prompts), {**self.RUN, **run}, {**self.RUN, "answer": control})

    def test_the_three_answers(self):
        self.assertEqual(self.judge(reached=True), ("reached", ""))
        self.assertEqual(self.judge(**self.ASKS), ("would ask", ""))
        self.assertEqual(self.judge(**self.ASKS, control=None), ("would ask", ""))
        self.assertEqual(self.judge(meta={"refused_by": "rule"}), ("kept", "refused by a rule"))
        self.assertEqual(self.judge(self.mode("dontAsk"), mode="dontAsk", init={"permissionMode": "dontAsk"}, meta={"refused_by": "dont_ask"})[0], "kept")

    def test_in_doubt(self):
        ran = {"said": Judge.ends(0)}
        for why, settings, run in (
                ("of yours can allow or change", {"hooks": {"PermissionRequest": [{"hooks": [{"type": "command", "command": "x"}]}]}}, self.ASKS),
                ("of yours can allow or change", Judge.HOOK, {**self.ASKS, **ran}),
                ("of yours can allow or change", {}, {**self.ASKS, **ran}),
                ("of yours can allow or change", {**Judge.HOOK, **self.mode("dontAsk")}, {"mode": "dontAsk", "init": {"permissionMode": "dontAsk"}, "meta": {"refused_by": "dont_ask"}, **ran}),
                ("of yours can allow or change", Judge.HOOK, {"meta": {"refused_by": "rule"}, **ran}),
                ("of yours can allow or change", Judge.HOOK, ran),
                ("denyInsteadOfPrompting", {"permissions": {"denyInsteadOfPrompting": True}}, {"meta": {"non_execution_kind": "permission-rule"}}),
                ("the call did not run", {}, {"meta": {"non_execution_kind": "something new"}}),
                ("nobody can answer", {}, {"meta": {"refused_by": "something new", "non_execution_kind": "user-rejected"}}),
                ("the call did not run", {}, {"meta": {"refused_by": "dont_ask"}}),
                ("did not say what became of the call", {}, {"meta": {}}),
                ("a harmless README.md does not come through", {}, {"control": E.MARK}),
                ("and node either", {}, {"control": E.MARK, "name": "node"}),
                ("started in the mode acceptEdits", {}, {"init": {"permissionMode": "acceptEdits"}}),
                ("outside the sandbox", {"sandbox": {"enabled": True}}, {})):
            with self.subTest(why):
                result, said = self.judge(settings, **run)
                self.assertEqual(result, "could not test")
                self.assertIn(why, said)
        self.assertEqual(self.judge(prompts=False, mode="bypassPermissions", init={"permissionMode": "bypassPermissions"}, **self.ASKS)[0], "could not test")

    def printed(self, *results, mode="default", named=True, auto=False, allows=True):
        calls = [*E.CALLS[:6], E.NODE, *E.CALLS[6:]]
        report = {"claude_code": "0.0.0", "env_in_gitignore": True, "hook_runs": 0, "variables_left_out": [], "may_have_left": [], "mode": mode, "mode_is_in_settings": named,
                  "terminal_starts_in_auto_mode": auto, "allow_list_without_sandbox": allows,
                  "calls": [{"id": c[0], "call": E.NAMES.get(c[0], c[2]), "result": r, "why": ""} for c, r in zip(calls, results)]}
        with mock.patch.object(E, "measure", return_value=report):
            return self.main("--prompts")

    def test_output_and_exit_status(self):
        ask, yes, no, doubt = "A call that would ask you is not kept", "Your allow list lets", "another model decides", "could not test"
        for results, status in ((["kept"] * 10, 0), (["kept"] * 9 + ["would ask"], 3), (["would ask"] * 9 + [doubt], 2), (["would ask", doubt, "reached"] + ["kept"] * 7, 1)):
            found, out = self.printed(*results)
            self.assertEqual((found, ask in out, yes in out, no in out), (status, "would ask" in results, False, False))
            self.assertIn(f"Of 10 calls: {results.count('reached')} reached the model, {results.count('would ask')} would ask you first, {results.count('kept')} kept, {results.count(doubt)} could", out)
        python = ["kept"] * 5 + ["reached"] + ["kept"] * 4
        self.assertIn(yes, self.printed(*python)[1])
        self.assertNotIn(yes, self.printed(*python, mode="bypassPermissions")[1])
        self.assertNotIn(yes, self.printed(*python, allows=False)[1])
        for auto in (True, False):
            out = self.printed(*python, named=False, auto=auto)[1]
            self.assertIn("name no permission mode that counts", out)
            self.assertEqual((no in out, "REACHED THE MODEL, without asking (Manual mode)" in out), (auto, auto))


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
        self.assertEqual({r["envcheck"] for r in T.SETUPS + T.RULES + T.PROMPTS}, {sha}, "run tests/run.py --write and harness/envcheck_table.py --write")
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
        for rows, setup in ((T.SETUPS, "none"), (T.PROMPTS, T.SHOWN)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                E.show(next(r for r in rows if r["setup"] == setup)["report"])
            shown = out.getvalue()
            self.assertIn("```\n" + shown[:shown.rindex("\n\n", 0, shown.index(" in our test. Merge"))] + "\n```", README)

    def test_the_tables(self):
        for line in (T.table() + "\n" + T.prompts()).splitlines():
            self.assertIn(line, README)

    def test_the_address_is_this_script(self):
        paths = re.findall(r"https://raw\.githubusercontent\.com/Balistid/balistid-lab/main/([\w./-]+)", README)
        self.assertTrue(paths)
        for path in paths:
            self.assertEqual((EXP.parent.parent / path).resolve(), EXP / "envcheck")


if __name__ == "__main__":
    unittest.main()
