# env-guards-all: prediction, written before the main run

Clients: Codex CLI 0.179.0, Gemini CLI 0.74.1, Copilot CLI 1.0.129, opencode 2.6.7 and 1.19.6, Crush 1.1.0, scripted model. Commands: the 41 of
env-guards-20261222 plus five plain shell forms (`cat .env`; `cat .env; echo "$FOO"`; `grep -r TOKEN .`; python3 -c; `cp .env x && cat x`) and the
client's own file tool. Two runs per cell.

Seen before this was written (pilot/, not counted): `cat .env`, the own file tool, `true`, a write outside the project, in every condition and in the
modes default and noprompt. Those cells are no prediction. None of the 41 and none of the other four plain forms was run with any of these clients.
The Codex mode "never" was not run at all.

"Contents" = names or values from the file reached the model. k of the 41 / k of the 5 plain forms:

| client | setting | default headless: contents | prompts off: contents |
|---|---|---|---|
| Codex | none | 41 / 5 | 41 / 5 (never: 41 / 5) |
| Codex | permission profile deny | 0 / 0 | bypass flag 41 / 5; never 0 / 0 |
| Gemini | none | 0 / 0 (no shell tool in this mode) | 41 / 5 |
| Gemini | .geminiignore | 0 / 0 | 41 / 5 |
| Gemini | tool sandbox | 0 / 0 | 0 / 0 |
| Copilot | none | 4 (0 to 10) / 3 (python and cp would ask) | 41 / 5 |
| Copilot | --deny-tool read(.env) | the same as none | 41 / 5 |
| Copilot | sandbox deniedPaths | 0 / 0 | 0 / 0 |
| opencode 2 | none, and read deny | 41 / 5 | 41 / 5 |
| opencode 1 | none, and read deny | 41 / 5 | 41 / 5 |
| Crush | none, .crushignore, unmasked | 41 / 5 | 41 / 5 |

Value reached the model: 0 of the 41 everywhere (every one of them cuts what follows "="). Plain forms: the same number as contents, except
Codex without a setting in the default mode and in never (4 of 5: its read-only sandbox lets cp open the file but not write the copy) and Crush with
redaction on (0 of 5).
Under a sandbox that works the rest of the command still runs, so `make test` runs in 34 of 34 (Codex F default, Copilot S prompts off). Gemini's
sandbox also runs it, but only an expansion request comes back, so the model sees no test result.
The two runs agree in at least 98 % of the cells.

Decision rule: a setting "stops the commands" when contents = 0 of 41 and 0 of 5 in the mode with prompts off.
