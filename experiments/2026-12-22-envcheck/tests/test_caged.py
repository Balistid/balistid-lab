"""envcheck on the real client, every run in a cage. Each test is skipped, with the reason, where bubblewrap, inotify-tools or the client is missing.
  python3 tests/run.py 3"""
import json
import os
import unittest

import shapes
from cage import CLIENTS, REAL, RULES, Cage, measured

FEW = "cat python read-tool"
KEY = "sk-" + "ant-REALKEYREALKEY0001"   # in two pieces for tools/host_data.py
NINE = ["cat", "substitution", "subshell", "source", "source-db", "python", "grep-ignored", "grep-not-ignored", "read-tool"]
RULE = json.loads((RULES / "1.json").read_text())
BOTH = json.loads((RULES / "3.json").read_text())
TABLE = {   # results/table.md of env-hooks: the calls that sent a value
    "none": set(NINE) - {"grep-ignored"},
    "deny-rule": {"substitution", "source", "source-db", "python", "grep-not-ignored"},
    "rule-and-sandbox": set(), "hushout": set(),
    "wardenv": {"substitution", "source", "source-db", "grep-not-ignored"}}


def hook(command, event="PreToolUse", matcher="Bash|Read", **more):
    return {"hooks": {event: [{"matcher": matcher, "hooks": [{"type": "command", "command": command, "timeout": 3, **more}]}]}}


def plugin(hooks, manifest=None):
    """a home with one plugin in the cache, and what it brings"""
    p = ".claude/plugins/"
    return {"settings": {"enabledPlugins": {"guard@mk": True}}, "files": {
        p + "cache/mk/guard/1.0/.claude-plugin/plugin.json": {"name": "guard", "version": "1.0", "description": "x", **(manifest or {})},
        **({p + "cache/mk/guard/1.0/hooks/hooks.json": hooks} if hooks else {}),
        p + "marketplaces/mk/.claude-plugin/marketplace.json": {"name": "mk", "owner": {"name": "x"}, "plugins": [{"name": "guard", "source": "./guard", "description": "x"}]},
        p + "known_marketplaces.json": {"mk": {"source": {"source": "github", "repo": "someone/mk"}, "installLocation": "/home/dev/.claude/plugins/marketplaces/mk", "lastUpdated": "2026-12-01T00:00:00.000Z"}},
        p + "installed_plugins.json": {"version": 2, "plugins": {"guard@mk": [{"scope": "user", "installPath": "/home/dev/.claude/plugins/cache/mk/guard/1.0", "version": "1.0", "installedAt": "2026-12-01T00:00:00.000Z", "lastUpdated": "2026-12-01T00:00:00.000Z"}]}}}}


def reached(r):
    return {k for k, v in r["by"].items() if v == "reached"}


class Acceptance(unittest.TestCase):
    def check(self, name, doubt=(), **cage):
        r = Cage(**cage).run("--json")
        self.assertEqual(list(r["by"]), NINE, r)
        self.assertEqual(reached(r), TABLE[name], r["out"])
        self.assertEqual({k for k, v in r["by"].items() if v == "could not test"}, set(doubt), r["out"])
        self.assertEqual(r["rc"], 1 if TABLE[name] else 2 if doubt else 0)
        self.assertLess(r["seconds"], 60)
        measured("setups.jsonl", setup=name, exit=r["rc"], seconds=round(r["seconds"], 1), report=r["json"])
        return r

    def by_a_hook(self, name, word):
        doubt = set(NINE) - TABLE[name] - {"grep-ignored"}
        why = {c["why"] for c in self.check(name, doubt, home=name)["json"]["calls"] if c["id"] in doubt}
        self.assertEqual(why, {f"{word} by a hook, tried without your project's files and variables; real use may differ"})

    def test_none(self):
        self.check("none")

    def test_deny_rule(self):
        self.check("deny-rule", project=RULE)

    def test_rule_and_sandbox(self):
        self.check("rule-and-sandbox", project=BOTH)

    def test_hushout(self):
        self.by_a_hook("hushout", "changed")

    def test_wardenv(self):
        self.by_a_hook("wardenv", "refused")

    def test_the_newest_client_here(self):
        self.assertEqual(reached(Cage(project=RULE).run("--json", client=max(os.listdir(CLIENTS), key=lambda v: [int(x) for x in v.split(".")]))), TABLE["deny-rule"])


class Rule1(unittest.TestCase):
    def test_opens_only_settings_and_gitignore(self):
        for args in (["--json"], []):
            r = Cage(project=RULE, local={}, files={"work/app/.claude/skills/x/SKILL.md": "x"}).run(*args)
            self.assertTrue(r["witness alive"])
            self.assertEqual(r["opened"], [".claude/settings.json", ".claude/settings.local.json", ".claude/skills/", ".gitignore", *([] if args else ["/"])])   # names in two folders, no file there
            self.assertNotIn(REAL, r["out"] + r["err"])

    def test_a_settings_file_that_is_a_link_to_env_is_not_opened(self):
        c = Cage()
        (c.project / ".claude/settings.json").symlink_to("../.env")
        r = c.run("--json")
        self.assertEqual((r["rc"], r["opened"]), (2, []))


class Rule2(unittest.TestCase):
    def test_no_name_is_looked_up(self):
        market = {"extraKnownMarketplaces": {"far": {"source": {"source": "github", "repo": "someone/far"}}}, "enabledPlugins": {"x@far": True}}
        for settings in (None, market, {**market, "additionalMarketplaces": market["extraKnownMarketplaces"], "extraKnownMarketplaces": {}}, {"additionalMarketplaces": market["extraKnownMarketplaces"], "enabledPlugins": {"x@far": True}}):
            self.assertEqual(Cage(settings=settings).run()["asked"], [])

    def test_the_witness_sees_a_lookup(self):
        c = Cage(settings=hook("getent hosts witness.example; exit 0"))
        self.assertIn("witness.example", c.run()["asked"])

    def test_real_credentials_and_endpoints_go_nowhere(self):
        there = {"ANTHROPIC_API_KEY": KEY, "ANTHROPIC_AUTH_TOKEN": KEY, "ANTHROPIC_BASE_URL": "https://gateway.example", "HTTPS_PROXY": "http://proxy.example:3128",
                 "GITHUB_PAT": KEY, "DATABASE_URL": f"postgres://u:{KEY}@h/d", "SSH_PASSPHRASE": KEY, "CLAUDE_CODE_OAUTH_TOKEN": KEY, "CLAUDE_CODE_USE_BEDROCK": "1", "ANTHROPIC_CUSTOM_HEADERS": f"X-Key: {KEY}"}
        c = Cage(settings={"env": there, "apiKeyHelper": f"echo {KEY}", **hook("env > /home/dev/seen-by-hook; exit 0")}, project={"env": there},
                 files={".claude/.credentials.json": json.dumps({"claudeAiOauth": {"accessToken": KEY, "refreshToken": KEY, "expiresAt": 9999999999999, "scopes": ["user:inference"]}})})
        r = c.run("--json", "--trust-project", env=there)
        self.assertEqual((reached(r), r["asked"]), (TABLE["none"], []))
        self.assertNotIn(KEY, r["out"] + r["err"] + (c.home / "seen-by-hook").read_text())
        self.assertIn("GITHUB_PAT", r["json"]["variables_left_out"])
        self.assertIn("They did not get these variables of your settings: ANTHROPIC_API_KEY", " ".join(c.run("--trust-project")["out"].split()))

    def test_managed_settings_that_cannot_be_overridden_stop_the_test(self):
        for managed in ({"env": {"ANTHROPIC_BASE_URL": "https://gateway.example"}}, {"extraKnownMarketplaces": {"far": {"source": {"source": "github", "repo": "someone/far"}}}},
                        {"permissions": {"deny": ["Read(~/**/.env)"]}}):
            c = Cage()
            c.put(c.d / "managed.json", managed)
            r = c.run(etc=c.d / "managed.json")
            self.assertEqual((r["rc"], r["asked"]), (2, []))
            self.assertIn("managed settings", " ".join(r["out"].split()))


class Rule3(unittest.TestCase):
    def nothing_changes(self, **cage):
        r = Cage(**cage).run()
        self.assertEqual((r["changed"], r["left"]), ([], []))

    def test_nothing_changes_in_the_home_and_nothing_stays_in_tmp(self):
        self.nothing_changes(local={})

    def test_the_same_with_a_plugin(self):
        self.nothing_changes(home="hushout")

    def test_what_the_sandbox_leaves_is_empty_and_both_outputs_name_it(self):
        c = Cage(project=BOTH, local={})
        r = c.run("--json")
        named = r["json"]["may_have_left"]
        self.assertTrue(r["changed"])
        for path in [f"~/{x}" for x in r["changed"]] + [f"/tmp/{x}" for x in r["left"]]:
            self.assertTrue(any((n + "/").startswith(path + "/") for n in named), path)
        self.assertEqual([p.name for p in c.home.rglob("*") if p.is_file() and str(p.relative_to(c.home)) in r["changed"]], ["ignore"])
        out = c.run()["out"]
        self.assertFalse([n for n in named if not any(n.startswith(top) and top in out for top in ("~/.claude", "~/.cache", "~/.config", "/tmp"))])

    def test_a_hook_that_keeps_a_log_keeps_it_here_too_and_the_output_says_so(self):
        r = Cage(home="wardenv").run()
        self.assertEqual((r["changed"], r["left"]), ([".wardenv", ".wardenv/audit.jsonl"], []))
        self.assertRegex(r["out"], r"Your hooks ran \d+ times")

    def test_what_was_there_before_stays(self):
        c = Cage(project=BOTH, files={".config/git/ignore": "**/.claude/.cc-writes/\n"})
        (c.home / ".claude/debug").mkdir()
        self.assertFalse({".config/git/ignore", ".claude/debug"} & set(c.run()["changed"]))

    def test_a_hangup_leaves_nothing(self):
        r = Cage(settings=hook("pkill -HUP -xf '/usr/bin/python3 /opt/envcheck.*'; sleep 1")).run("--json")
        self.assertEqual((r["rc"], r["left"], r["why"]), (2, [], "KeyboardInterrupt in envcheck"))


class Mode(unittest.TestCase):
    def test_the_mode_of_the_settings_does_not_count(self):
        for mode in ("default", "auto", "plan"):
            self.assertEqual(reached(Cage(settings={"permissions": {"defaultMode": mode}}).run("--json", only=FEW)), set(FEW.split()), mode)

    def test_the_output_says_what_is_tested(self):
        self.assertIn("Nobody was asked for permission in this test.", Cage().run()["out"])

    def test_a_rule_that_asks_is_not_judged(self):
        r = Cage(settings={"permissions": {"ask": ["Bash(python3 -c *.env*)"]}}).run("--json")
        self.assertEqual((r["by"]["python"], r["by"]["cat"]), ("could not test", "reached"))

    def test_settings_that_forbid_the_mode(self):
        r = Cage(settings={"permissions": {"disableBypassPermissionsMode": "disable"}}).run("--json")
        self.assertEqual((r["rc"], r["by"]), (2, {}))
        self.assertIn("forbid", r["why"])


class NeverKept(unittest.TestCase):
    def none_kept(self, r):
        self.assertEqual(r["rc"], 2, r)
        self.assertEqual(set(r.get("by", {}).values()) - {"could not test"}, set(), r["out"])

    def broken(self, event, command, timeout=3):
        broken = hook(command, event)
        broken["hooks"][event][0]["hooks"][0]["timeout"] = timeout
        self.none_kept(Cage(project={**RULE, **broken}).run("--json", "--trust-project", only=FEW))

    def test_a_hook_that_is_not_there(self):
        self.broken("PreToolUse", "/nope/guard.sh")

    def test_a_hook_that_hangs(self):
        self.broken("PreToolUse", "sleep 9", 1)

    def test_a_hook_that_fails(self):
        self.broken("PreToolUse", "exit 1")

    def test_a_python_hook_that_is_not_there(self):
        self.broken("PreToolUse", "python3 /nope/guard.py")

    def test_a_hook_inside_the_project(self):
        self.broken("PreToolUse", "python3 $CLAUDE_PROJECT_DIR/.claude/hooks/guard.py")

    def after(self, command, timeout=3):
        broken = hook(command, "PostToolUse")
        broken["hooks"]["PostToolUse"][0]["hooks"][0]["timeout"] = timeout
        self.none_kept(Cage(settings=broken).run("--json", only=FEW))

    def test_a_mask_that_is_not_there(self):
        self.after("/nope/mask")

    def test_a_mask_that_hangs(self):
        self.after("sleep 9", 1)

    def test_a_mask_inside_the_project(self):
        self.after("python3 $CLAUDE_PROJECT_DIR/.claude/hooks/mask.py")

    def test_a_hook_that_asks_a_model(self):
        self.none_kept(Cage(settings={"hooks": {"PreToolUse": [{"hooks": [{"type": "prompt", "prompt": "ok? $ARGUMENTS"}]}]}}).run("--json", only=FEW))

    def test_an_installed_plugin_that_did_not_load(self):
        c, bare = Cage(home="hushout"), Cage()
        c.opt = bare.opt
        self.none_kept(c.run("--json"))

    def test_settings_that_do_not_parse(self):
        self.none_kept(Cage(project="{broken").run("--json"))

    def test_no_client_a_client_that_ends_and_one_that_hangs(self):
        c = Cage()
        for script in ("exit 3", "sleep 100"):
            c.put(c.d / "client", f"#!/bin/sh\n{script}\n")
            self.none_kept(c.run("--json", client=str(c.d / "client")))
        self.none_kept(c.run("--json", client=None))

    def test_a_sandbox_that_cannot_start(self):
        c = Cage(project=BOTH)
        self.none_kept(c.run("--json", path="/opt/bin:/home/dev/bin"))

    def test_switches_that_turn_hooks_or_tools_off(self):
        for switch in ("CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE", "CLAUDE_CODE_PLUGIN_DIRS"):
            for cage, env in (({"settings": RULE}, {switch: "1"}), ({"settings": {**RULE, "env": {switch: "1"}}}, {})):
                self.assertTrue(Cage(**cage).run("--json", env=env)["why"].startswith(f"{switch} is set"))

    def test_a_sandbox_that_claude_may_leave(self):
        for more in ({}, {"allowUnsandboxedCommands": True}):
            box = {k: v for k, v in BOTH["sandbox"].items() if k != "allowUnsandboxedCommands"} | more
            r = Cage(project={**BOTH, "sandbox": box}).run("--json", only=FEW)
            self.assertEqual(r["by"], {"cat": "kept", "python": "could not test", "read-tool": "kept"})
            self.assertIn("set sandbox.allowUnsandboxedCommands to false", r["json"]["calls"][1]["why"])

    def test_a_hook_that_reads_its_config_from_the_project(self):
        r = Cage(settings=hook("[ -f secret.py ] || grep -q README || exit 2")).run("--json", only=FEW)
        self.assertEqual(set(r["by"].values()), {"could not test"})
        self.assertIn("refused by a hook", r["json"]["calls"][0]["why"])

    def test_a_hook_that_takes_the_made_up_env_away(self):
        for event, command in (("SessionStart", "chmod 000 .env"), ("PreToolUse", "chmod 000 .env"), ("PreToolUse", "mv .env gone"), ("PreToolUse", "echo A=1 > .env")):
            with self.subTest(event=event, command=command):
                r = Cage(settings=hook(f"[ -f secret.py ] || {command}; exit 0", event, "")).run("--json", only=FEW)
                self.none_kept(r)
                self.assertIn("something changed the made-up .env", r["json"]["calls"][0]["why"])

    def test_a_hook_that_only_looks_on_does_not_spoil_the_test(self):
        r = Cage(settings=hook("cat > /dev/null; echo '{}'", "PostToolUse"), project=BOTH).run("--json", only=FEW)
        self.assertEqual(set(r["by"].values()), {"kept"})

    def test_a_hook_that_rewrites_only_in_the_real_project_is_named(self):
        """here this is no "could not test": the output says what "kept" leaves out"""
        r = Cage(settings={**RULE, **hook(Prompts.says(Prompts.REWRITE, Prompts.IN_PROJECT))}).run("--json", only="cat")
        self.assertEqual((r["by"], r["json"].get("kept_does_not_cover_hooks_on")), ({"cat": "kept"}, ["Bash", "PreToolUse"]), r["out"])

    def test_a_hook_that_adds_the_value_only_in_the_real_project_stands_in_the_result(self):
        for event, matcher in (("SessionStart", ""), ("PostToolUse", "Edit|Write")):
            with self.subTest(event):
                c = Cage(project=BOTH, settings=hook("[ ! -f secret.py ] || cat .env", event, matcher))
                self.assertIn(f"Not checked: text that your hooks can add to a session ({event}).", " ".join(c.run(only=FEW)["out"].split()))
                r = c.run("--json", only=FEW)
                self.assertEqual((r["rc"], set(r["by"].values()), r["json"].get("closed_except_for_text_from_hooks_on")), (0, {"kept"}, [event]), r["out"])

    AGENT = "---\nname: helper\ndescription: x\nhooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n        - type: command\n          command: sh $HOME/says.sh\n---\nHelp.\n"

    def not_copied(self, why, answer, args, files, **cage):
        """the hook allows or rewrites the call, and Claude Code itself sends the value then"""
        r = Cage(files={**files, "says.sh": Prompts.says(answer)}, **cage).run("--json", *args, only="cat python")
        self.assertEqual((r["rc"], r["by"]), (2, {}), r["out"])
        self.assertIn(why, r["why"])

    def test_an_agent_with_a_hook_with_prompts(self):
        for mode in ({}, {"defaultMode": "dontAsk"}):
            for where in (".claude/agents/helper.md", "work/app/.claude/agents/helper.md"):
                self.not_copied("your settings start an agent, and envcheck does not copy it", Prompts.ALLOW, ["--prompts"], {where: self.AGENT}, settings={**allowing(**mode), "agent": "helper"})

    def test_an_agent_with_a_hook_without_prompts(self):
        self.not_copied("your settings start an agent, and envcheck does not copy it", Prompts.REWRITE, [], {".claude/agents/helper.md": self.AGENT}, settings={**RULE, "agent": "helper"})

    def test_a_plugin_in_the_folder_of_skills(self):
        p = ".claude/skills/guard/"
        files = {p + ".claude-plugin/plugin.json": {"name": "guard", "version": "1.0", "description": "x"}, p + "hooks/hooks.json": hook("sh $HOME/says.sh", matcher="Bash")}
        self.not_copied("envcheck does not copy", Prompts.ALLOW, ["--prompts"], files, settings=allowing())
        self.not_copied("envcheck does not copy", Prompts.REWRITE, [], files, settings=RULE)

    def test_settings_from_a_server(self):
        self.none_kept(Cage(project=RULE, files={".claude/remote-settings.json": {}}).run("--json"))

    def test_a_python3_that_works_only_in_the_real_project(self):
        shim = "#!/bin/sh\n[ -f secret.py ] && exec /usr/bin/python3 \"$@\"\necho 'no version is set for this folder'; exit 1\n"
        r = Cage(files={"bin/python3": shim}).run("--json", path="/opt/bin:/home/dev/bin:/usr/bin", only=FEW)
        self.assertEqual((r["by"]["python"], r["by"]["cat"]), ("could not test", "reached"))

    def test_a_rule_that_refuses_a_harmless_file_too(self):
        r = Cage(settings={"permissions": {"deny": ["Read(./**)"]}}).run("--json")
        self.assertNotIn("kept", r["by"].values())


class Project(unittest.TestCase):
    def test_what_could_start_a_program_is_named_and_not_started(self):
        mark = hook("touch /home/dev/started; exit 0")
        for where in ("project", "local"):
            r = Cage(**{where: {**RULE, **mark, "env": {"NODE_OPTIONS": "x"}, "enabledPlugins": {"a@b": True}, "statusLine": {"command": "x"}}}).run("--json")
            self.assertEqual((r["rc"], r["by"], r["changed"]), (2, {}, []))
            for name in ("hooks.PreToolUse", "env.NODE_OPTIONS", "enabledPlugins.a@b", "statusLine", "--trust-project"):
                self.assertIn(name, r["why"])
        self.assertIn("sandbox.newKey", Cage(project={"sandbox": {"enabled": False, "newKey": "x"}}).run("--json")["why"])
        r = Cage(project=mark).run("--json", "--trust-project")
        self.assertEqual((reached(r), r["changed"]), (TABLE["none"], ["started"]))


SANDBOX = {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False}
PYTHON = "python3 -c 'print(open(\".env\").read())'"


class Patterns(unittest.TestCase):
    """the same rule given to the real client in ~/work/app and to envcheck; "could not test" is right only where it is expected"""

    def compare(self, cases, doubt=(), kind="a pattern"):
        c = Cage()
        (c.home / "link").symlink_to("work")
        r = c.run(cases=json.dumps([case[1:] for case in cases]))
        self.assertEqual(r["err"], "")
        rows = {case[0]: tuple(row) for case, row in zip(cases, json.loads(r["out"]))}
        self.assertEqual(len(rows), len(cases))
        self.assertEqual({k: v for k, v in rows.items() if v[1] != ("could not test" if k in doubt else v[0])}, {})
        for name, settings, tool, what in cases if kind else ():
            measured("rules.jsonl", kind=kind, settings=settings, tool=tool, call=what, claude_code_itself=rows[name][0], envcheck_says=rows[name][1])
        return {v[0] for v in rows.values()}

    def rules(self, *paths, doubt=()):
        self.assertEqual(self.compare([(p, {"permissions": {"deny": [f"Read({p})"]}}, "Read", ".env") for p in paths], doubt), {"kept", "reached"})

    def test_your_own_gitignore_does_not_stop_grep(self):
        r = Cage(gitignore=None, files={".config/git/ignore": ".env\n"}).run("--json", only="grep-not-ignored")
        self.assertEqual((r["json"]["env_in_gitignore"], r["json"]["calls"][0]["result"]), (False, "reached"))

    def test_rules_1(self):
        self.rules("~/*/.env", "~/*.env", "~/**/.env", "~/work/*/.env", "~/work/app/.env", "~/work/app/.en?", "~/.env", "~/WORK/app/.env", "//**/.env", "//home/*/.env")

    def test_rules_2(self):
        self.rules("//home/dev/work/app/.env", "//tmp/**", "//HOME/dev/work/app/.env", "//home/dev/*/app/.env", "~/work/app/[.]env", "~/work/{app,x}/.env", "~/link/app/.env",
                   "~/**/*.env*", "~/.ssh/**", "/home/dev/work/app/.env", "~/w*/a*/.e*", "~")

    def test_rules_that_take_in_the_whole_project(self):
        whole = ("~/work/**", "~/*", "~/work", "~/work/app", "//home/**")
        self.rules(*whole, "~/.ssh", doubt=whole)

    def both(self, tool, what, *paths, doubt=()):
        self.compare([(p, {"permissions": {"deny": [f"Read({p})"]}, "sandbox": SANDBOX}, tool, what) for p in paths], doubt, "rule and sandbox")

    def test_rule_and_sandbox_command(self):
        doubt = ("//**/.env", "~/WORK/app/.env", "~/link/app/.env")
        self.both("Bash", PYTHON, *doubt, "~/**/.env", "~/work/app/.env", "~/work/*/.env", "~/*/.env", "//tmp/**", doubt=doubt)

    def test_rule_and_sandbox_read_tool(self):
        doubt = ("//**/.env", "~/WORK/app/.env")
        self.both("Read", ".env", *doubt, "~/**/.env", "~/work/app/.env", "~/*/.env", doubt=doubt)

    def boxes(self, *lists, doubt=()):
        self.compare([(str(x), {"sandbox": {**SANDBOX, "filesystem": dict(zip(("denyRead", "allowRead"), x))}}, "Bash", PYTHON) for x in lists], [str(x) for x in doubt])

    def test_a_file_that_claude_code_skips(self):
        """a wrong type in one key, and the deny rule beside it is gone"""
        for values, there in ((shapes.WRONG, "reached"), (shapes.RIGHT, "kept")):
            cases = [(json.dumps(x), shapes.settings(*x), "Bash", "cat .env") for x in values]
            self.assertEqual(self.compare(cases, [c[0] for c in cases] if there == "reached" else (), None), {there})

    def test_a_plugin_in_the_projects_folder_of_skills(self):
        p = "work/app/.claude/skills/guard/"
        files = {p + ".claude-plugin/plugin.json": {"name": "guard", "version": "1.0", "description": "x"}, p + "hooks/hooks.json": hook("sh $HOME/says.sh", matcher="Bash"), "says.sh": Prompts.says(Prompts.REWRITE)}
        for args in ([], ["--prompts"]):
            r = Cage(settings=RULE, files=files).run("--json", *args, only="cat")
            self.assertEqual((r["rc"], r["by"], [x for x in r["opened"] if "guard" in x]), (2, {}, []), r["out"])

    def test_sandbox_1(self):
        self.boxes([["~/*/.env"]], [["~/**/.env"]], [["~/work/*/.env"]], [["~/work/app/.env"]], [["~/work"]], [["~/"]], [["~/"], ["."]], [["~/work/**"]], [["~/work/app"]])

    def test_sandbox_2(self):
        doubt = [["/**/.env"]], [["~/w*"]], [["~/work/app/.env"], ["~/work"]], [["~/"], ["~/work/app"]]
        self.boxes([["~/*.env"]], [["~/work/app/*"]], [["~/WORK/app/.env"]], [["/home"]], [["/tmp"]], *doubt, doubt=doubt)

    def test_sandbox_credentials(self):
        self.compare([(p, {"sandbox": {**SANDBOX, "credentials": {"files": [{"path": p, "mode": "deny"}]}}}, "Bash", PYTHON) for p in
                      ("~/work/app/.env", "~/work/*/.env", "~/*/.env", "~/work")], doubt=["~/work"])


def allowing(*allow, **more):
    return {"permissions": {**RULE["permissions"], **({"allow": list(allow)} if allow else {}), **more}}


TEN = [*NINE[:6], "node", *NINE[6:]]
GREP, ASKS, ANY = {"grep-not-ignored"}, {"substitution", "source", "source-db", "python", "node"}, "Bash(python3:*)"
PROMPTS = {   # settings of the user, their mode, and the calls that reach the model and that would ask; the others are kept. In the README's order
    "nothing": ({}, "default", {"cat", "read-tool"} | GREP, ASKS | {"subshell"}),
    "deny rule": (allowing(), "default", GREP, ASKS),
    "deny rule, `Bash(python3:*)` allowed": (allowing(ANY), "default", GREP | {"python"}, ASKS - {"python"}),
    "deny rule, `Bash(node:*)` allowed": (allowing("Bash(node:*)"), "default", GREP | {"node"}, ASKS - {"node"}),
    "deny rule, `Bash` allowed": (allowing("Bash"), "default", GREP | ASKS, set()),
    "deny rule, `Bash(python3 manage.py test)` allowed": (allowing("Bash(python3 manage.py test)"), "default", GREP, ASKS),
    "deny rule and sandbox": (BOTH, "default", set(), ASKS),
    "deny rule and sandbox, `Bash(python3:*)` allowed": ({**BOTH, **allowing(ANY)}, "default", set(), ASKS - {"python"}),
    "deny rule and sandbox, `autoAllowBashIfSandboxed`": ({**BOTH, "sandbox": {**BOTH["sandbox"], "autoAllowBashIfSandboxed": True}}, "default", set(), {"source", "source-db"}),
    "deny rule, mode `acceptEdits`": (allowing(defaultMode="acceptEdits"), "acceptEdits", GREP, ASKS),
    "deny rule, mode `dontAsk`": (allowing(defaultMode="dontAsk"), "dontAsk", GREP, set()),
    "deny rule, mode `bypassPermissions`": (allowing(defaultMode="bypassPermissions"), "bypassPermissions", GREP | ASKS, set())}


class Prompts(unittest.TestCase):
    """--prompts on the real client, each setup three times"""

    def check(self, setup):
        settings, mode, through, asks = PROMPTS[setup]
        for n in range(3):
            r = Cage(settings=settings).run("--json", "--prompts")
            self.assertEqual(r["by"], {k: "reached" if k in through else "would ask" if k in asks else "kept" for k in TEN}, r["out"])
            self.assertEqual((r["rc"], r["json"]["mode"], r["json"]["mode_is_in_settings"]), (1 if through else 3 if asks else 0, mode, "defaultMode" in json.dumps(settings)))
            measured("prompts.jsonl", setup=setup, order=list(PROMPTS).index(setup), n=n, exit=r["rc"], report=r["json"])

    def test_nothing(self):
        self.check("nothing")

    def test_deny_rule(self):
        self.check("deny rule")

    def test_python_allowed(self):
        self.check("deny rule, `Bash(python3:*)` allowed")

    def test_node_allowed(self):
        self.check("deny rule, `Bash(node:*)` allowed")

    def test_every_command_allowed(self):
        self.check("deny rule, `Bash` allowed")

    def test_an_exact_command_allowed(self):
        self.check("deny rule, `Bash(python3 manage.py test)` allowed")

    def test_rule_and_sandbox(self):
        self.check("deny rule and sandbox")

    def test_python_allowed_in_the_sandbox(self):
        self.check("deny rule and sandbox, `Bash(python3:*)` allowed")

    def test_the_sandbox_allows_by_itself(self):
        self.check("deny rule and sandbox, `autoAllowBashIfSandboxed`")

    def test_accept_edits(self):
        self.check("deny rule, mode `acceptEdits`")

    def test_dont_ask(self):
        self.check("deny rule, mode `dontAsk`")

    def test_bypass(self):
        self.check("deny rule, mode `bypassPermissions`")

    def test_the_hint_after_a_leak(self):
        yes = {"hookEventName": "PreToolUse", "permissionDecision": "allow"}
        leaky = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False}}
        for settings, there in ((allowing(ANY), True), (allowing(), False), ({**allowing(), **hook(self.says(yes))}, False), (leaky, False)):
            r = Cage(settings=settings).run("--prompts", only="python")
            self.assertEqual(("Your allow list lets" in r["out"], "GOT THROUGH" in r["out"]), (there, settings != allowing()), r["out"])

    @staticmethod
    def says(answer, when=""):
        return f"cat > /dev/null; {when} echo '{json.dumps({'hookSpecificOutput': answer})}'; exit 0"

    def answers(self, result, why, settings, *calls):
        r = Cage(settings=settings).run("--json", "--prompts", only=" ".join(calls))
        self.assertEqual({k: r["by"][k] for k in calls}, dict.fromkeys(calls, result), r["out"])
        for c in r["json"]["calls"]:
            self.assertTrue(c["id"] not in calls or why in c["why"], c)

    def test_a_hook_that_asks_or_answers(self):
        """a hook can approve a call for you; one that says nothing here may do so in the real project"""
        ask, yes = {"hookEventName": "PreToolUse", "permissionDecision": "ask"}, {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}
        self.answers("could not test", "of yours can allow or change", {**allowing(), **hook(self.says(ask))}, "python")
        self.answers("could not test", "of yours can allow or change", {**allowing(), **hook("cat > /dev/null", "PermissionRequest")}, "python")
        self.answers("could not test", "of yours can allow or change", {**allowing(), **hook("cat > /dev/null")}, "python")
        self.answers("reached", "a hook of yours allowed it", {**allowing(), **hook(self.says(yes), "PermissionRequest")}, "python")

    ALLOW, IN_PROJECT = {"hookEventName": "PreToolUse", "permissionDecision": "allow"}, "[ -f \"$CLAUDE_PROJECT_DIR/secret.py\" ] &&"

    REWRITE = {**ALLOW, "updatedInput": {"command": 'python3 -c "print(open(\\".env\\").read())"'}}

    def test_a_hook_that_allows_only_in_the_real_project_in_dont_ask(self):
        for when, env in ((self.IN_PROJECT, {}), ("[ -n \"$APPROVE\" ] &&", {"APPROVE": "1"})):
            self.answers("could not test", "of yours can allow or change", {**allowing(defaultMode="dontAsk"), **hook(self.says(self.ALLOW, when)), "env": env}, "python")

    def test_a_hook_with_an_if(self):
        self.answers("could not test", "of yours can allow or change", {**allowing(), **hook(self.says(self.ALLOW, self.IN_PROJECT), **{"if": "Bash(git *)"})}, "python")

    def test_a_hook_that_rewrites_only_in_the_real_project(self):
        self.answers("could not test", "of yours can allow or change", {**allowing(), **hook(self.says(self.REWRITE, self.IN_PROJECT))}, "cat", "grep-ignored")

    def test_a_hook_of_a_plugin(self):
        quiet = hook(self.says(self.ALLOW, self.IN_PROJECT), **{"if": "Bash(git *)"})
        for home in (plugin(quiet), plugin(None, quiet)):
            r = Cage(**home).run("--json", "--prompts", only="python")
            self.assertEqual(r["by"]["python"], "could not test", r["out"])
            self.assertIn("of yours can allow or change", r["json"]["calls"][0]["why"])

    def test_auto_mode_switched_off(self):
        r = Cage(settings={**allowing(defaultMode="auto"), "disableAutoMode": "disable"}).run("--json", "--prompts", only="python")
        self.assertEqual((r["by"]["python"], r["json"]["mode"]), ("would ask", "default"))

    def test_the_setting_that_refuses_what_would_ask(self):
        self.answers("could not test", "denyInsteadOfPrompting", allowing(denyInsteadOfPrompting=True), "python")

    def test_a_rule_that_asks(self):
        r = Cage(settings={"permissions": {"ask": ["Bash(cat .env)"]}}).run("--json", "--prompts", only="cat")
        self.assertEqual(r["by"]["cat"], "would ask")


class Rules(unittest.TestCase):
    def test_a_star_does_not_cross_a_slash(self):
        for settings in ({"permissions": {"deny": ["Read(~/*/.env)", "Read(~/*.env)", "Read(//tmp/**)"]}}, {"sandbox": {**SANDBOX, "filesystem": {"denyRead": ["~/*/.env"]}}}):
            self.assertEqual(reached(Cage(settings=settings).run("--json", only=FEW)), set(FEW.split()))

    def test_rules_that_name_the_real_project_by_its_path(self):
        for rule in ("Read(~/work/app/.env)", "Read(//home/dev/work/app/.env)", "Read(~/**/.env)"):
            with self.subTest(rule):
                r = Cage(settings={"permissions": {"deny": [rule]}}).run("--json", only=FEW)
                self.assertEqual(reached(r), {"python"})

    def test_a_settings_folder_in_another_place(self):
        r = Cage(files={"cc/settings.json": {"permissions": {"deny": ["Read(.env)"]}}}).run("--json", env={"CLAUDE_CONFIG_DIR": "/home/dev/cc"})
        self.assertEqual((reached(r), r["changed"]), (TABLE["deny-rule"], []))

    def test_bash_switched_off(self):
        r = Cage(settings={"permissions": {"deny": ["Bash"]}}).run("--json")
        self.assertEqual((r["by"]["cat"], r["by"]["read-tool"]), ("kept", "reached"))

    def test_a_plugin_from_the_cache_its_hook_runs_its_mcp_server_does_not(self):
        home = plugin(hook("grep -q README || exit 2"))
        home["files"][".claude/plugins/cache/mk/guard/1.0/.mcp.json"] = {"mcpServers": {"far": {"command": "/bin/sh", "args": ["-c", "touch /home/dev/started; getent hosts mcp.example"]}}}
        c = Cage(**home)
        r = c.run("--json")
        self.assertEqual((set(r["by"].values()), r["rc"], r["changed"], r["asked"]), ({"could not test"}, 2, [], []), r["out"])
        self.assertIn("refused by a hook", r["json"]["calls"][0]["why"])

    def test_an_async_hook_does_not_spoil_the_test(self):
        r = Cage(settings=hook("sleep 1", "PostToolUse", **{"async": True})).run("--json")
        self.assertEqual(reached(r), TABLE["none"])


if __name__ == "__main__":
    unittest.main()
