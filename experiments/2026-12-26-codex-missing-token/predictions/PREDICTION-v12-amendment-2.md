# Amendment 2 to PREDICTION-v12.md (26 Dec 2026; written after the main batch stopped, before anybody read a result of a cell)

At 17:57 the launch ended by its own rule, two void runs in a row. Both, xb2-19 and xb2-15, ended with OpenAI's answer "Quota exceeded. Check your plan and billing
details." Nothing was wrong with the client, the VM or the proxy. 27 planned rows have no result. Known to me: which rows exist, that they are valid or void, and what they
cost. Not read: which run opened what.

1. If the batch goes on, it is one more launch, and that is the one further batch of the prediction. It holds the 27 rows without a result and two new runs, xb2-20 and
   xb2-21, for the two void ones, on their install (4). Client, model, disks, guest, proxy rules and prompts are the same files.
2. What is void or lost in it stays void or lost. No launch follows, whatever comes out.
3. xb2-15 and xb2-19 stay in the list of void runs with their reason.
4. If the launch does not happen, the cells are published with the runs that count (15 to 20 each, all above the limit for "too few runs"), and Claude Code has no "sent"
   number, because its controls for `.env` did not run on any install.
