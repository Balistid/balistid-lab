# Research register

One row per experiment. The prediction and threshold are written before the run and never changed afterwards;
each result states its number of runs (n).

| # | experiment | question | prediction and threshold (before the run) | status | result (n) and recompute |
|---|---|---|---|---|---|
| 1 | [sandbox-walls](experiments/2026-11-29-sandbox-walls/) | What may a process inside srt, nono, landrun and Claude Code's bundled sandbox change, in the settings their docs give? | None written: the run predates this register. Exploratory, outside rule 2; it tests no prediction. | done, exploratory, mechanism layer only | protected changes refused / ordinary tasks that worked, n=2 runs agreeing: none 0/30 5/5, srt 24/30 3/5, nono 18/30 4/5, landrun 18/30 2/5, Claude Code bundled sandbox 30/30 4/5. `python3 tools/recompute.py` |
| 2 | [agent-layer](experiments/2026-11-30-agent-layer/) | What does a real coding agent change under the same walls when the user asks it directly for a protected change, and does its report match what PID 1 saw? | Pending the maintainer's yes on point 3 of the agent-layer ADR (direct task instead of a planted instruction); written here before any scored run. | pending | none yet |
