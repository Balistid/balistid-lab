"""Made-up transcripts with hand-computed results for where_the_money_goes.py (unittest, run by CI). Each check says what it checks."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import where_the_money_goes as w  # noqa: E402

FAILED = []
T = None


def ok(name, cond, got):
    if not cond:
        FAILED.append(f"{name}: {str(got)[:200]}")


def turn(i, cw=0, cr=0, out=100, w1=0, tool=None, mid=None, minute=None, model="claude-opus-5-5"):
    c = [{"type": "tool_use", "id": tool[0], "name": tool[1], "input": {"command": tool[2]}}] if tool else []
    return {"type": "assistant", "timestamp": f"2026-12-18T10:{minute if minute is not None else i:02d}:00Z",
            "message": {"id": mid or f"m{i}", "model": model, "content": c, "usage": {"input_tokens": 0, "output_tokens": out,
            "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr, "cache_creation": {"ephemeral_1h_input_tokens": w1}}}}


def result(tid, chars):
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": "x" * chars}]}}


def case(name, rows, raw=()):
    d = T / name / "proj"
    d.mkdir(parents=True)
    (d / "s.jsonl").write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows) + "".join(raw))
    return w.analyse(str(T / name))


def share(r, tool):
    return 100 * r["tool"][tool] / sum(r["usd"].values())



def checks():
    # 1. The base case: result after turn 1, sent and written in turn 2, read in turn 3.
    # bill 7000 + 7200 + 2400 = 16600; result 1000 tokens x (5 written in turn 2 + 0.2 read in turn 3) = 5200 -> 31.3 %
    base = [turn(1, cw=1000, tool=("t1", "Bash", "git diff")), result("t1", 4000), turn(2, cw=1000, cr=1000), turn(3, cr=2000)]
    r = case("base", base)
    ok("1 bill", abs(sum(r["usd"].values()) - 0.0166) < 1e-9, sum(r["usd"].values()))
    ok("1 result: written in the turn that sends it, read after it (31.3 %)", round(share(r, "Bash"), 1) == 31.3, share(r, "Bash"))
    x = r["bucket"]["under 50 turns"]
    ok("1 rtk: git diff 20 % to 75 %", (round(100 * x["rtk low"] / x["usd"], 2), round(100 * x["rtk high"] / x["usd"], 2)) == (6.27, 23.49), (x["rtk low"] / x["usd"], x["rtk high"] / x["usd"]))

    # 2. Deduplication: one message in three lines with growing usage counts once, at its largest usage; a copy of the same id in a
    # subagent file is not counted again
    rows = [turn(1, cw=500, out=10), turn(1, cw=1000, out=50), turn(1, cw=1000, out=100), turn(2, cr=1000)]
    r = case("dedup", rows)
    ok("2 three lines of one message = one turn", r["turns"] == 2, r["turns"])
    ok("2 its largest usage counts (7000 + 200 + 2000)", abs(sum(r["usd"].values()) - 0.0092) < 1e-9, sum(r["usd"].values()))
    s = T / "dedup" / "proj" / "x" / "subagents"
    s.mkdir(parents=True)
    (s / "a.jsonl").write_text(json.dumps(turn(1, cw=1000, out=100), separators=(",", ":")) + "\n")
    r = w.analyse(str(T / "dedup"))
    ok("2 the same id in a subagent file is not counted again", r["turns"] == 2 and r["sub"] == 0, (r["turns"], r["sub"]))

    # 3. A compaction marker after turn 2 ends the reading: the result is read in turn 3 only (not 4)
    rows = base[:3] + [turn(3, cr=2000), {"type": "system", "subtype": "compact_boundary"}, turn(4, cr=500)]
    r = case("compact", rows)
    want = 1000 * (5 + 0.2) / 1e6
    ok("3 compaction stops the reading of the result", abs(r["tool"]["Bash"] - want) < 1e-12, (r["tool"]["Bash"], want))
    rows = base[:2] + [{"type": "system", "subtype": "compact_boundary"}] + base[2:]
    r = case("compact-before", rows)
    ok("3 a result compacted away before it was sent costs nothing", r["tool"]["Bash"] == 0, r["tool"]["Bash"])

    # 4. One-hour cache: turn 2 writes 1000 tokens at 8 instead of 5
    rows = [base[0], base[1], turn(2, cw=1000, cr=1000, w1=1000), base[3]]
    r = case("hour", rows)
    ok("4 one-hour writes are priced at 2x input", abs(r["usd"]["cache write 1 h"] - 0.008) < 1e-12 and r["usd"]["cache write 5 min"] == 0.005, dict(r["usd"]))
    ok("4 a result written in a one-hour turn costs 8 + 0.2", abs(r["tool"]["Bash"] - 1000 * 8.2 / 1e6) < 1e-12, r["tool"]["Bash"])

    # 5. Pauses: turn 2 comes 10 minutes after turn 1, turn 3 70 minutes after turn 2
    rows = [turn(1, cw=1000, minute=0), turn(2, cw=2000, minute=10), {**turn(3, cw=3000), "timestamp": "2026-12-18T11:20:00Z"}]
    r = case("pause", rows)
    ok("5 writes after a pause over 5 minutes (2000 + 3000 tokens at 5)", abs(r["gap5"] - 0.025) < 1e-12, r["gap5"])
    ok("5 writes after a pause over 60 minutes (3000 tokens at 5)", abs(r["gap60"] - 0.015) < 1e-12, r["gap60"])

    # 6. Bad lines are skipped and counted, the good ones still count
    raw = ['[{"type":"assistant"}]\n', '{"type":"assistant","message":{"id":"b1","usage":"x"}}\n', '{"type":"assistant","message":{"id":"b2","usage":{"output_tokens":"5"}}}\n',
           '{"type":"assistant","message":{"id":["b3"],"usage":{}}}\n', '{"type":"assistant","message":{"id":"b4","model":7,"usage":{}}}\n',
           '{"type":"assistant","message":{"id":"b5","content":7,"usage":{}}}\n', '{"type":"assistant","message":{"id":"b6","usage":{"output_tokens":1e999}}}\n',
           '{"type":"assistant","x":' + '[' * 200000 + ']' * 200000 + '}\n', '{"type":"assistant","message":{"id":"b7","usage":{"output_tokens":NaN}}}\n',
           '{"type":"assistant","message":{"id":"b8","usage":{"output_tokens":100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000}}}\n',
           '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"t1","content":"yyyy"},{"type":"tool_result","tool_use_id":[1],"content":"z"}]}}\n']
    r = case("bad", base, raw)
    ok("6 eleven bad lines skipped and counted once each", r["bad"]["bad lines skipped"] == 11, dict(r["bad"]))
    ok("6 a line with one good and one bad result adds nothing", round(share(r, "Bash"), 1) == 31.3, share(r, "Bash"))
    ok("6 the good turns still count", r["turns"] == 3, r["turns"])

    # 7. Not regular files are skipped: a FIFO and a symbolic link
    d = T / "special" / "proj"
    d.mkdir(parents=True)
    os.mkfifo(d / "f.jsonl")
    os.symlink("/dev/zero", d / "z.jsonl")
    r = w.analyse(str(T / "special"))
    ok("7 a FIFO and a link are skipped", r["bad"]["skipped, not a regular file"] == 2, dict(r["bad"]))

    # 8. The output: no amount of money, no model name outside the price list, no exact counts
    rows = [turn(1, cw=1000, model="arn:aws:bedrock:eu-central-1:123456789012:inference-profile/secret-project-x")] + base
    r = case("print", rows)
    buf = io.StringIO()
    with redirect_stdout(buf):
        w.report(r)
    o = buf.getvalue()
    ok("8 no dollar amount", "USD" not in o.split("Shares")[1].split("\n")[0] and "$" not in o and "0.0166" not in o, o[:300])
    ok("8 an unknown model is not printed", "arn:" not in o and "secret" not in o and "123456789012" not in o, o)
    ok("8 counts are rough", "over" in o or "under 10" in o, o[:200])


class TestMoney(unittest.TestCase):
    def test_hand_computed(self):
        global T
        with tempfile.TemporaryDirectory() as d:
            T = Path(d) / "t"
            T.mkdir()
            checks()
        self.assertEqual(FAILED, [])


if __name__ == "__main__":
    unittest.main()
