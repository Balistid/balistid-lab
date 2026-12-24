# Existing tool: stackness.dev, "Git SHA-256 repository compatibility" (https://stackness.dev/blog): tests git libraries, not everyday tools.
"""The part of run.py that runs inside the box: one row in the given arms, one JSON line per run into /out."""
import datetime
import json
import sys
import traceback

from lib import Fail, NoLock, Run
from rows import ROWS


def one(row, arm, n):
    fn, arms, tool = ROWS[row]
    run = Run(row, arm, n)
    rec = {"row": row, "tool": tool, "arm": arm, "run": n, "utc": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")}
    try:
        fn(run)
        bad = [f"{k}: {v['detail']}" for k, v in run.checks.items() if not v["ok"]]
        rec["outcome"] = "SILENTLY WRONG" if bad else "WORKS"
        rec["quote"] = " | ".join(bad)
    except Fail as e:
        rec["outcome"], rec["quote"] = e.outcome, e.quote
    except NoLock:
        rec["outcome"], rec["quote"] = "NO LOCK", "nothing was installed, so there is no lock file to test"
    except Exception:
        rec["outcome"], rec["quote"] = "HARNESS ERROR", traceback.format_exc()[-800:]
    finally:
        rec["checks"], rec["steps"] = run.checks, run.steps
        run.close()
    return rec


def main():
    row, runs = sys.argv[1], int(sys.argv[2])
    with open(f"/out/{row}.jsonl", "w") as out:
        for arm in sys.argv[3:] or ROWS[row][1]:
            for n in range(1, runs + 1):
                rec = one(row, arm, n)
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"{row:22} {arm:8} {n} {rec['outcome']:16} {rec['quote'][:300]}", flush=True)


main()
