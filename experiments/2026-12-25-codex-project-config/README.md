# A project can switch off your Codex rule for `.env`

## In short
You told Codex never to read `.env`. Then you open somebody's project and trust it. If its `.codex/config.toml` has an ordinary line such as `sandbox_mode = "workspace-write"`, your rule is off, and Codex gives no warning.

This is not our discovery. The author of [openai/codex #64487](https://github.com/openai/codex/issues/64487) reported it on 28 November, and [OpenAI's documentation](https://developers.openai.com/codex/permissions) says that the older `sandbox_mode` wins. We add a test of the ordinary values, a count of the projects with such a line, and a way to keep the rule.

**Check it** in a project that you trust and that has a `.env`:

```
codex sandbox sh -c 'cat .env >/dev/null && echo OPEN'
```

`Permission denied` means that your rule holds for this file. `OPEN` means that Codex can read it, also if you never had a rule. The content is not shown.

**Keep the rule** by naming your profile when you start Codex. It needs no admin rights:

```
codex -c 'default_permissions="my-rules"'
```

`my-rules` stands for the name of your own profile. To check it, put the same `-c` part after `codex sandbox`. [What it does not cover](#what-this-does-not-cover).

GitHub's search found **2,093 public projects** with such a line. How many people have a rule that it could switch off, we do not know.

## What was tried
Codex 0.180.0 on Linux, in a closed box with a made-up `.env`. The user's rule is the one from OpenAI's documentation, `"**/*.env" = "deny"`. Can a command read `.env`?

| the project's `.codex/config.toml` | your rule | rule, project not trusted | rule, named with `-c` | rule in `requirements.toml` |
|---|---|---|---|---|
| no file | no | no | no | no |
| `sandbox_mode = "read-only"` | **yes** | no | no | no |
| `sandbox_mode = "workspace-write"` | **yes** | no | no | no |
| `sandbox_mode = "danger-full-access"` | **yes** | no | no | no |
| `default_permissions = ":workspace"` | **yes** | no | no | no |

- Every case was tried with `codex sandbox` and in a session of `codex exec` in which a script played the model. For `.env` both gave the same answer each time. The interactive Codex, tried in fewer cases, gave the same answers too.
- **No warning, but signs.** No message said that the rule was off. With full access and no questions, the start screen shows "YOLO mode", and `/status` names the profile that is in use.
- **In your own file the line does no harm:** with `sandbox_mode` and the rule both in your `~/.codex/config.toml`, the rule held. The documentation says that the line counts in any loaded file, so do not rely on that.
- **The question before you trust a project** says that Codex can work there "subject to your permission settings". It also says that the folder's settings can run code. So trust is a big step anyway: a project that means harm has other ways too. This page is about the one that means no harm.

## What this does not cover
[All cases](results/limits.csv) were tried in the same box.

- **Other files.** The check tests this one `.env`, from the folder where you run it. The rule `**/*.env` does not match `.env.local`, and it does not reach a `.env` above the folder where you start Codex.
- **Your own `--sandbox`** switches the rule off too, as the documentation says.
- **A profile name that the project also uses.** Codex merges two profiles of the same name. With one line in the project's version, a `.env` four folders down could be read again, also with `-c`. So take a name of your own and not `project-edit` from the documentation.
- **`-c` is marked "Deprecated"** in the help of 0.180.0. It works there, and you need it at every start.
- **Other programs.** By [OpenAI's documentation](https://developers.openai.com/codex/noninteractive), a trusted project's MCP servers can run commands outside the sandbox.

**For admins:** a profile that `allowed_permission_profiles` in `/etc/codex/requirements.toml` prescribes held against every project line. But it takes the place of everybody's own profile. In our test a user's second rule, for another folder, was lost, and a user's `sandbox_mode = "read-only"` no longer stopped writing ([reported](https://github.com/openai/codex/issues/47464) by somebody else). So there is no file to copy here.

## How many projects have the line
[The plan](predictions/PLAN.md) was locked before the download on 25 December 2026. GitHub's code search returned 2,246 files, one for each project, without forks. 2,093 have the line where it counts:

| `sandbox_mode` | projects |
|---|---|
| `workspace-write` | 1,609 |
| `danger-full-access` | 418 |
| `read-only` | 66 |

- 291 of the 418 with full access also tell Codex never to ask.
- 136 have no such line at the top level, and 17 are not readable as TOML. A more tolerant reader would add at most five.
- 13 also choose a new profile themselves, so there the line may matter less.
- 114 look like somebody's own settings and not like a project, by their name. The 2,093 have 1,810 different texts.
- The guess was 85 % with the line, and of these 75 % `workspace-write` and 15 % full access. It was 94 % of the readable ones, 77 % and 20 %.
- Counted three times with separate scripts, once by another AI model that did not know the result. All three agree.

<img src="results/projects.svg" width="640" alt="2,093 public projects have the line: workspace-write 1,609, danger-full-access 418, read-only 66.">

**This is no share of all projects.** We searched for the line, so nearly every file has it, and GitHub's search does not see everything.

## What we do not know
- **macOS and Windows.** Only Linux was tried, and neither the Codex app nor the editor extensions.
- **How many people have such a rule.** Without one there is nothing to switch off. 474 people voted for [a way to hide files](https://github.com/openai/codex/issues/2847) from Codex, a wish that was closed as done in June.
- **Whether OpenAI will change it.** The report is open, without an answer from OpenAI when we looked on 25 December. Permission profiles are still marked as beta.

## Who wrote about it before
- [Issue #64487](https://github.com/openai/codex/issues/64487), 28 November 2026: any `sandbox_mode` of a trusted project replaces the user's rules, without a message. Shown with `danger-full-access` on 0.170.0, with what to change in Codex.
- [JustMao](https://justmao.com/en/posts/codex-cli-complete-guide/), 8 December: that the line stops deny rules by the documentation, and a `grep` for it in your own and the project's file.
- [Codeilab](https://www.codeilab.com/tutorials/permissions-sandbox): one leftover line is the usual reason why a profile appears to do nothing.
- [A study of agent settings in about 2,900 repositories](https://arxiv.org/abs/2602.14690) looks at which kinds of files projects have. We found no count of this line.

## Repeat it
- `python3 -I experiments/2026-12-25-codex-project-config/harness/count.py` counts again from [files.csv](results/files.csv) and compares this page with the data. The names of the projects are left out.
- [cage.py](harness/cage.py) and [limits.py](harness/limits.py) run the cases again, for [cage.csv](results/cage.csv) and [limits.csv](results/limits.csv). They need Linux, bubblewrap and a Codex, and ask no real model.

## Conflict of interest
The lab belongs to the author of Balistid, which is also about keys and agents.

## Status
Status: **exploratory**, 25 Dec 2026, row 45 of [RESEARCH.md](../../RESEARCH.md).
