# Where the money of a coding agent goes: over 100 thousand turns from over 1 000 real Claude Code transcripts

## In short
I wanted to know where the money of a long coding agent session goes. I priced over 100 thousand turns from over 1 000
Claude Code transcripts of one developer at API prices.

1. Reading the cached context is 55.3 % of the bill. Writing it to the cache is 19.1 % for the 1 hour kind and 9.6 % for
   the 5 minute kind.
2. The agent's own output is 16.1 %.
3. Tool results are 12.2 % of the bill. Bash output alone is 8.9 %.
4. Transcripts over 300 turns make 72.4 % of the bill. In them Bash output is 6.9 % of their bill, so rtk's default
   would save 0.3 to 0.9 %.

One developer, one style, and 88.7 % of the bill is one model, Opus 5.5. I did not run rtk, its savings are read from
its README. The raw transcripts are private.
Full method and limits below.

Status: **done, exploratory.** Row 21 of [RESEARCH.md](../../RESEARCH.md). The prediction was written down before the first computation, but not registered in RESEARCH.md before it, so by ENGINEERING.md rule 2 this result is exploratory. Draft of 18 December 2026, not public yet. Aggregates only: no message text, paths, project names, commands or amounts of money.
Files: [where_the_money_goes.py](where_the_money_goes.py) (sha256 fbc15a06e3d61aafa956d878452f2056df1e69dce2dc4161baf7815db4eb1db2), its tests [tests/test_money.py](tests/test_money.py), the output of our run [results/output-20261218.md](results/output-20261218.md) (sha256 76413ac34d5878c3a4d3945003cf65758d1512ef1585921d5fe9da27168d7a32, made by running the script on 18 Dec 2026 with Python 3.14.10, not edited by hand), prices [sources/anthropic-pricing-20261218.md](sources/anthropic-pricing-20261218.md).

## Question
In long, real sessions of a coding agent, what share of the bill goes to what: reading the cached context, writing it, output, tool results? And what does that leave for tools that shorten command output, such as rtk (rtk-ai/rtk, about 90 thousand ★)?

## Data
One developer's own Claude Code transcripts on one machine, up to 18 Dec 2026: over 100 main transcripts, over 1 000 subagent transcripts, over 100 thousand assistant turns.
Every turn is priced at API prices, read on 18 Dec 2026 from platform.claude.com/docs/en/about-claude/pricing (the rows used: `sources/anthropic-pricing-20261218.md`). The developer pays by subscription, so the shares are of what the same work would cost through the API, not of what was paid.

## Results
| part of the bill | share |
|---|---|
| cache read | 55.3 % |
| cache write, 1 hour | 19.1 % |
| output | 16.1 % |
| cache write, 5 minutes | 9.6 % |
| fresh input | 0.0 % |

- Cache written in turns that came after a pause: over 5 minutes 13.1 % of the bill, over 60 minutes 10.1 %. These writes include what was new in those turns, not only the old context written again.
- Tool results, counted from the turn that first sends them until the next compaction: 12.2 % of the bill. Bash output alone: 8.9 %. File reads: 1.9 %. MCP tools: 0.7 %.
- Long transcripts carry the bill: transcripts over 300 turns (over 10 of them) make 72.4 % of it.

| transcript length | transcripts | share of the bill | Bash output share of its bill | rtk default would save |
|---|---|---|---|---|
| under 50 turns | over 1 000 | 9.6 % | 12.3 % | 0.6 to 2.4 % |
| 50 to 300 turns | over 100 | 18.0 % | 14.8 % | 0.7 to 2.5 % |
| over 300 turns | over 10 | 72.4 % | 6.9 % | 0.3 to 0.9 % |

## What this means for rtk
- rtk shortens the output of shell commands. In these transcripts that output is 7 % of the bill of long sessions. Even with the largest cuts rtk's README listed per command (commit 67a5958, lines 39 to 57; the current README has no such table), the saving stays under 1 % there and at most 2.5 % in shorter ones.
- The bill of a long session is the context read again on every turn and written to the cache: 84 % together, of which tool results are 12 %. The rest is the agent's own output (16 %).
- This agrees with Quesma (9/2026, short Terminal-Bench tasks: cost within ±5 %) and extends it to long sessions, which Quesma did not measure.
- It does **not** test rtk's headline "the best one listed today cuts total cost by 20.2%" (current README, line 55). That claim is about rtk *pipelines*, which also compress file reads and route large reads to a cheaper model, not about the default command filter. Our data says where such savings could come from at most: file reads are 1.9 % of this bill, command output 8.9 %; the remaining context is about 72 % and output 16 %.

## Weak points (each shifts the numbers; none is measured away)
1. **Prices are real, the token accounting is a model.** Prices are from the page above, read directly (cache hit for Opus 5.5 and Sonnet 5.5 is 0.05× input; 1-hour write 2×; 5-minute write 1.25×). The attribution of tool results is a model: 4 characters per token, written to the cache in the turn that first sends the result, read in every later turn until the transcript's next compaction marker. An earlier draft of ours used flat weights (read 0.1×, every write 1.25×); with the real prices the share of reads drops from 75 % to 55 % and the Bash share from an upper bound of 46 % to 9 %.
2. **88.7 % of the bill is one model, Opus 5.5** (Fable 5.2 6.3 %, Sonnet 5.5 4.7 %). Other models have other ratios of input, cache and output prices.
3. **One developer, one style.** Heavy use of subagents (most transcripts are subagents), long sessions, and most shell commands with a pipe. The 1-hour cache tier (19 % of the bill) depends on how the agent is set up. Someone with short sessions and few pipes will see more of a saving from rtk.
4. **rtk is not run.** Its reductions come from its README per kind of command (20 % low, up to 92 % high), commands with a pipe are left as they are, and no change in the agent's behaviour (asking for more output after a cut) is counted.
5. **A subscription is not the API.** The shares are of an API equivalent. Fast mode and US-only inference (`inference_geo`), which cost more, are not recognised; such turns are priced at base rates.

## How a reader checks it
`python3 -I where_the_money_goes.py` on their own machine: the same tables from their own transcripts; nothing leaves the machine and no amount of money is printed. `tests/test_money.py` runs the script on small made-up transcripts with hand-computed results: the attribution of one tool result (31.3 % of the bill), deduplication of a message written in several lines and of a copy in a subagent file, a compaction marker, one-hour cache, pauses, eleven kinds of broken lines (one of them a line with one good and one bad result, which adds nothing), a FIFO and a link, and that the output holds no amount, no unknown model name and no exact count.

## Conflict of interest (ENGINEERING.md V9)
The Lab belongs to the author of Balistid, a security project for computers that run coding agents. Balistid sells nothing that competes with rtk, but its author gains from measurements that people notice, and rtk sells a paid edition (RTK Pro), so neither side is neutral.

## Data and checking
ENGINEERING.md rule 1 (every result recomputable from data in the repository) is not met here, by decision: the transcripts are one person's private work. The raw transcripts are private and are not published, not even as a table per transcript: our numbers cannot be recomputed from this repository. What can be checked is the method: `python3 -I where_the_money_goes.py` on your own Claude Code transcripts gives the same tables for your own work, and `tests/test_money.py` shows the arithmetic on made-up transcripts with hand-computed results. Prices: `sources/anthropic-pricing-20261218.md`.
