"""python3 tests/run.py <workers> [--write] [part of a test's name ...]: the tests of test_caged.py, that many at a time.
--write also keeps what a full run measured in results/, if all of it passed."""
import argparse
import concurrent.futures
import json
import sys
import time
import unittest
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
warnings.simplefilter("ignore")
import cage   # noqa: E402
import test_caged   # noqa: E402


def flat(suite):
    return [t for x in suite for t in (flat(x) if isinstance(x, unittest.TestSuite) else [x])]


def one(test):
    result, start = unittest.TestResult(), time.time()
    test.run(result)
    for _, text in result.failures + result.errors:
        print(f"FAILED {test.id()}\n{text[-1500:]}", flush=True)
    for _, why in result.skipped:
        print(f"skipped {test.id()}: {why}", flush=True)
    return "failed" if not result.wasSuccessful() else "skipped" if result.skipped else "passed", time.time() - start, test.id()


a = argparse.ArgumentParser(description=__doc__)
a.add_argument("workers", type=int)
a.add_argument("--write", action="store_true")
a.add_argument("names", nargs="*")
a = a.parse_args()
tests = [t for t in flat(unittest.defaultTestLoader.loadTestsFromModule(test_caged)) if not a.names or any(n in t.id() for n in a.names)]
tests.sort(key=lambda t: "Patterns" not in t.id())   # the long ones first
began = time.time()
with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:
    done = list(pool.map(one, tests))
n = {k: sum(how == k for how, *_ in done) for k in ("passed", "failed", "skipped")}
print(f"{n['passed']} passed, {n['failed']} failed, {n['skipped']} skipped of {len(done)} in {time.time() - began:.0f} s")
if a.write and not a.names and n["passed"] == len(done):
    for name in ("setups.jsonl", "rules.jsonl", "prompts.jsonl"):
        rows = sorted(json.dumps(row) for file, row in cage.MEASURED if file == name)
        (cage.HERE.parent / "results" / name).write_text("\n".join(rows) + "\n")
sys.exit(n["failed"] > 0 or not n["passed"])
