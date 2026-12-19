# who-read: when a decoy is read, what do the logs say about who read it?

## In short
I wanted to know what Balistid Blue's logs say about who read a decoy file. 20 reads per kind, in a VM, no model.

1. The reader was named right in 100 of 100 reads, with the recorder and with the sensor only.
2. Who started it is another matter. A short shell in a service or in a scope had the right parent in 20 of 20 reads
   with the recorder. With the sensor only it was 3 of 20 and 1 of 20.
3. A running process that starts a short shell, as an agent does: the right parent in 20 of 20 reads with the recorder,
   0 of 20 with the sensor only.
4. Following the parent links in Laurel's records reached `claude` and `codex` in 20 of 20 reads with the recorder, and
   in 0 of 20 with the sensor only.
5. So with the sensor only, Blue can say "`cat` read it", and nothing here supports "an agent read it".

One boot per question, a quiet VM, one decoy. The two columns ran on different Blue builds too.
Full method, limits and raw data below.

Status: **done, exploratory, n = 1 boot per question.** Row 22 of [RESEARCH.md](../../RESEARCH.md). No model ran: the
"agents" are the command lines Claude Code and Codex build for a shell command, started by a script.

## Question
Balistid Blue puts decoy files into a home and rings when one is opened. Its line names the reader and the reader's
parent. How often are they right, how far up does the record lead when the read comes through a real agent's sandbox, and
what is lost when only Blue's sensor is installed, without its recorder?

## Result (15 Dec 2026, VM under TCG, one decoy, one read a second, 20 reads per kind)
**The reader was right in 100 of 100 reads, with and without the recorder. Who started it is another matter:**

| parent in Blue's line | recorder (who1, who2) | sensor only (who4) |
|---|---|---|
| a service's own process (who2, who4) | 0 of 20: `systemd-executor`, its own earlier program | 20 of 20 `systemd` |
| a short shell in a service | 20 of 20, 20 of 20 | **3 of 20**, else `?` |
| a short shell in a scope | 20 of 20, 20 of 20 | **1 of 20**, else `?` |
| a running process starts a short shell, as an agent does | 20 of 20, 20 of 20: the shell, not the process | **0 of 20**, else `?` |
| a running process reads the file itself | 0 of 20: its own earlier program | 20 of 20 `python3` |

| from the read up to the program that started it, 20 reads each | recorder (who3) | sensor only (who4) |
|---|---|---|
| Claude Code's sandbox: `claude` is reached | 20 | 0 |
| Claude Code's sandbox: the process above the sandbox | 0 | 0 |
| Codex's sandbox: `codex` is reached | 20 | 0 |
| Codex's sandbox: the process above the sandbox | **20, predicted 0** | 0 |
| no sandbox: the process above the shell | 20 | 0 |

- The second table follows the parent links in Laurel's records; Blue's own line does not do that. `claude` is the
  sandbox's helper, which is Claude Code's own binary.
- So with the sensor only, Blue can say "`cat` read it", and nothing here supports "an agent read it".
- Control: no record of the decoy in 10 s without a read, and none outside the reads' own windows (who1, who2, who4).
- Time from the read to Blue's line: median 0.37 to 0.38 s, at most 1.0 s (who1, who4); who2: median
  0.60 s, at most 2.45 s. Nearly all of it is the service looking once a second.

## What was not as predicted
- who1: short shells were expected to lose their parent in half the reads or more and lost none; the running process that
  reads for itself was expected to have the right parent and never had; Laurel was expected to take 1 to 3 s, it took 0.02.
- who2 (void for its question): the parent of a service's own process was never `systemd`, expected in 18 or more.
- who3: the Codex chain was expected to break inside the sandbox and did not.
- who4: the unit of a short shell in a service was expected to be missing in 2 reads or more and was always there.

## Limits
- **The two columns differ in more than the recorder.** who1 to who3 ran on Blue c77ace2 with the recorder's rules, who4 on
  a3d9102 with the sensor only. The recorder's rules log every program start, the sensor alone has no such rule. That
  this is the cause fits the prediction; it was not isolated.
- **who2 is void for its question.** It was to delete the two exec rules, but the recorder locks the audit rules until a
  reboot, so they stayed. It counts only as a second run of who1's setup.
- who1's "a service's own process" is void: bash 5.3 forks for a command with a redirection, so `cat` was a child there too.
- One boot each, a quiet VM, one decoy. Whether the older records a chain needs are still there on a busy machine was not seen.
- Exploratory: the [predictions](predictions/) were written before their runs but reached this repository with the
  results, so nobody outside can check the order (ENGINEERING.md rule 2). who1's score was corrected after the run: its
  first version took a program start that carried the decoy's path as a read.
- Stored are reduced records: no path, argument or file name; the decoys' names stay in the VM. The boot tool and Blue's
  install files are not here, so this repository alone cannot repeat the runs.

## Files
- [harness/guest/](harness/guest/): who4's scripts in the guest, as they ran but for their first line and the spelling of one home path; who1 to who3 ran the same readers and chains in three
  boots. Throwaway VM only, as root. [harness/reduce_run.py](harness/reduce_run.py), [harness/score_who.py](harness/score_who.py);
  tests in [tests/](tests/).
- Recompute: `python3 tools/recompute.py experiments/2026-12-15-who-read/results/2026-12-15-who-read-who.json`.

Versions: Laurel 0.8.2, Claude Code 2.1.347 (its binary as the sandbox helper; the command line around it as 2.1.346's source builds it), Codex CLI 0.177.4, the host's bubblewrap.
