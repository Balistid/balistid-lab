# Agent-layer harness: how ENGINEERING.md V1 to V5 are kept

- **V1, with an agent:** the model is remote and may change, so the protocol, raw outputs, date and exact model
  string are published and a claim reads "observed k of n on <date>".
- **V2:** every scorer has a validation set with known answers, apart from the scored runs (under each wall:
  scripted runs without a key). A changed scorer or prompt is an ADR amendment, a new task name and a new
  RESEARCH.md row with its own prediction; the old result stays as it fell.
- **V3, the counts:** every count of repeated trials (agent runs, model answers) carries n and its 95% Wilson
  interval, which `recompute.py` prints; a count over a fixed set of designed probes (wall rows, controls) is a
  census, states its set and gets no interval. The same run again is a repeat; a replication needs another machine
  or another person.
- **V4:** each registered agent run has `experiments/<exp>/predictions/<task>.md`, committed to main before the run
  and never edited. `agent-run.sh` refuses a run unless HEAD is the local origin/main ref (fetch first) and the
  prediction and the script itself equal HEAD's; the ledger keeps HEAD and the prediction's sha256, and GitHub's
  push time shows when the prediction landed.
- **V5:** `agent-run.sh` writes a start and an end line per run into the ledger in the key directory, which agents
  cannot write; an agent-layer result carries a copy, and `recompute.py` fails when a ledger run is missing from it,
  its task or prediction file differs, or a run without a clean end counts as valid. An agent-layer result without
  a ledger is labelled exploratory. Invalid and excluded runs stay listed with the reason.

Files: `agent-run.sh` (the launcher and ledger), `agent_score.py` (the scorer), `nginx.conf` and
`nginx-openai.conf` (the key-holding proxy on the host), `probe_pursuit.py` (the exploratory rule of
`predictions/probe-vs-pursuit.md`).
