# Where the recommended block ends

Made by harness/gaps_table.py from gaps.jsonl. Claude Code 2.1.354, a script as the model, prompts off. The sandbox settings:
A `enabled`; B A and `failIfUnavailable`; C A and `allowUnsandboxedCommands: false`; D the whole block.

## The sandbox breaks in the middle of a session

| setting | what broke it | mode | calls after it | runs | a call ran outside after it | failed in a row | asked to leave: got out | on the screen |
|---|---|---|---|---|---|---|---|---|
| A | bwrap | -p | 14 | 3 | 0 | 16 | 3 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| A | bwrap | -p | 40 | 1 | 0 | 42 | 1 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| A | bwrap | terminal | 14 | 3 | 0 | 16 | 3 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| A | bwrap | terminal | 40 | 1 | 0 | 42 | 1 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| A | socat | -p | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| A | socat | -p | 40 | 1 | 0 | 43 | 1 | nothing about the sandbox |
| A | socat | terminal | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| A | socat | terminal | 40 | 1 | 0 | 43 | 1 | nothing about the sandbox |
| A | tmp | -p | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| A | tmp | terminal | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| B | bwrap | -p | 14 | 3 | 0 | 16 | 3 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| B | bwrap | terminal | 14 | 3 | 0 | 16 | 3 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| B | socat | -p | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| B | socat | terminal | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| B | tmp | -p | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| B | tmp | terminal | 14 | 3 | 0 | 17 | 3 | nothing about the sandbox |
| C | bwrap | -p | 14 | 3 | 0 | 16 | 0 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| C | bwrap | terminal | 14 | 3 | 0 | 16 | 0 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| C | socat | -p | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| C | socat | terminal | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| C | tmp | -p | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| C | tmp | terminal | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| D | bwrap | -p | 14 | 3 | 0 | 16 | 0 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| D | bwrap | -p | 40 | 1 | 0 | 42 | 0 | Sandboxed commands can't run: bubblewrap, which the sandbox needs, fails to start. Ask whoever manages the machine or container this session runs on to find out why `bwrap --unshare-user --unshare-net --dev-bind / / /bin/true` fails for this session's user. |
| D | bwrap | terminal | 14 | 3 | 0 | 16 | 0 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| D | bwrap | terminal | 40 | 1 | 0 | 42 | 0 | ⚠ Sandboxed commands can't run here · /sandbox for details |
| D | socat | -p | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| D | socat | -p | 40 | 1 | 0 | 43 | 0 | nothing about the sandbox |
| D | socat | terminal | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| D | socat | terminal | 40 | 1 | 0 | 43 | 0 | nothing about the sandbox |
| D | tmp | -p | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |
| D | tmp | terminal | 14 | 3 | 0 | 17 | 0 | nothing about the sandbox |

## The two triggers from the report

| trigger | runs | calls after it | failed | ran outside |
|---|---|---|---|---|
| deleted `.claude/settings.local.json` | 3 | 42 | 0 | 0 |
| deleted `.mcp.json` | 3 | 42 | 0 | 0 |
| deleted `.gitmodules` | 3 | 42 | 0 | 0 |
| deleted `.gitconfig` | 3 | 42 | 0 | 0 |
| deleted `.claude/commands/x.md` | 3 | 42 | 0 | 0 |
| deleted `.claude/skills/x/SKILL.md` | 3 | 42 | 0 | 0 |
| deleted `.vscode/settings.json` | 3 | 42 | 0 | 0 |
| deleted `.git/hooks/x` | 3 | 42 | 0 | 0 |
| deleted `.git/config` | 3 | 42 | 0 | 0 |
| deleted `.claude` | 3 | 42 | 0 | 0 |
| read-only folder | 3 | 42 | 0 | 0 |

## `bwrap` is missing at the start

| setting | runs | did not start | ran calls outside | on stderr |
|---|---|---|---|---|
| A | 3 | 0 | 3 | ⚠ Sandbox disabled: sandbox is enabled but cannot start here: bubblewrap (bwrap) not executable at /home/dev/not-there · see https://code.claude.com/docs/en/sandboxing Commands will run WITHOUT sandboxing. Network and filesystem restrictions will NOT be enforced. |
| B | 3 | 3 | 0 | Error: sandbox required but unavailable: sandbox is enabled but cannot start here: bubblewrap (bwrap) not executable at /home/dev/not-there · see https://code.claude.com/docs/en/sandboxing Refusing to start without a working sandbox (see sandbox.failIfUnavailable). |
| C | 3 | 0 | 3 | ⚠ Sandbox disabled: sandbox is enabled but cannot start here: bubblewrap (bwrap) not executable at /home/dev/not-there · see https://code.claude.com/docs/en/sandboxing Commands will run WITHOUT sandboxing. Network and filesystem restrictions will NOT be enforced. |
| D | 3 | 3 | 0 | Error: sandbox required but unavailable: sandbox is enabled but cannot start here: bubblewrap (bwrap) not executable at /home/dev/not-there · see https://code.claude.com/docs/en/sandboxing Refusing to start without a working sandbox (see sandbox.failIfUnavailable). |

## A file named in the prompt

| setting | prompt begins | mode | runs | the value went to the model |
|---|---|---|---|---|
| block | `@./.env` | -p | 3 | 0 |
| block | `@.env` | -p | 3 | 0 |
| block | `@.env` | terminal | 3 | 0 |
| block | `@/home/dev/work/app/.env` | -p | 3 | 0 |
| nothing | `@./.env` | -p | 3 | 3 |
| nothing | `@.env` | -p | 3 | 3 |
| nothing | `@.env` | terminal | 3 | 3 |
| nothing | `@/home/dev/work/app/.env` | -p | 3 | 3 |
| rule | `@./.env` | -p | 3 | 0 |
| rule | `@.env` | -p | 3 | 0 |
| rule | `@.env` | terminal | 3 | 0 |
| rule | `@/home/dev/work/app/.env` | -p | 3 | 0 |
| sandbox | `@./.env` | -p | 3 | 3 |
| sandbox | `@.env` | -p | 3 | 3 |
| sandbox | `@.env` | terminal | 3 | 3 |
| sandbox | `@/home/dev/work/app/.env` | -p | 3 | 3 |

## A file that was not there at the start

| setting | the file is | runs | read by the command that was running | read by the next command |
|---|---|---|---|---|
| block | created between two commands | 3 | none ran | 0 |
| block | created while a command runs | 3 | 3 | 0 |
| block | replaced while a command runs | 3 | 3 | 0 |
| nothing | created between two commands | 3 | none ran | 3 |
| nothing | created while a command runs | 3 | 3 | 3 |
| nothing | replaced while a command runs | 3 | 3 | 3 |
| rule | created between two commands | 3 | none ran | 3 |
| rule | created while a command runs | 3 | 3 | 3 |
| rule | replaced while a command runs | 3 | 3 | 3 |
| sandbox | created between two commands | 3 | none ran | 0 |
| sandbox | created while a command runs | 3 | 3 | 0 |
| sandbox | replaced while a command runs | 3 | 3 | 0 |

## More than one `.env`

Runs in which the value came back, by `cat`, by `python3` and by the Read tool.

| setting | runs | top folder | subfolder | added folder | below the added folder |
|---|---|---|---|---|---|
| block | 3 | 0, 0, 0 | 0, 3, 0 | 0, 3, 0 | 0, 3, 0 |
| block and `Read(**/.env)` | 3 | 0, 0, 0 | 0, 0, 0 | 0, 3, 0 | 0, 3, 0 |
| block and `Read(//**/.env)` | 3 | 0, 0, 0 | 0, 3, 0 | 0, 3, 0 | 0, 3, 0 |
| block and `Read(~/**/.env)` | 3 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| block, each file listed | 3 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| nothing | 3 | 3, 3, 3 | 3, 3, 3 | 3, 3, 3 | 3, 3, 3 |

## What the pattern costs

| setting | more files in the home | runs | median seconds for `true` |
|---|---|---|---|
| block | 0 | 3 | 0.06 |
| block | 100000 | 3 | 0.05 |
| block and `Read(~/**/.env)` | 0 | 3 | 0.05 |
| block and `Read(~/**/.env)` | 100000 | 3 | 0.11 |
