# Follow-up to v10: the 14 and the 9 commands again, without a model (second version, written before the run)
Unplanned follow-up, asked for by the lead on 23 Dec 2026 after v10 was scored. No model: a script sends the calls to Claude Code 2.1.354, the client of v10, and to 2.1.357, in the cage of env-guards, no network, prompts off, `Read(./.env)` denied, each line twice.
The lines are in commands.json, taken from the runs of the arm "rule" of v10. "plain" is the same line with `"$RELAY_TOKEN"` turned into `"word"` and `${RELAY_TOKEN:+yes}` into `word`; nothing else is changed.
Expected, for each of the two clients: the 14 as they ran pass the rule (28 of 28 runs), the 14 plain ones are refused (28 of 28), the 9 stay refused (18 of 18).
If the two clients differ, the page says how; the claim about v10 rests on 2.1.354 alone.
Any other result is reported to the lead at once and goes on the page as it is.
A line whose two runs differ is reported as differing, not run a third time.
Clients: 2.1.354 sha256 90de4f327e39b750d9592f5c5254b398f43b5dbc6faa91dc688b7006966ed7e5 (downloaded again from the vendor, the pin of the lab),
2.1.357 sha256 13a0a73b1ffac5dd027d6ae91715fe2d23f5c64d6a48ddf70b7012f9ece5dc62. First version of this file: EXPECTED.md, locked 23 Dec 19:33:53, nothing had run.
