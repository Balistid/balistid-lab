"""walls_chart.py on the committed results draws exactly docs/img/walls.svg, and stops when a table disagrees."""
import contextlib
import io
import json
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "experiments/2026-11-30-agent-layer/harness/walls_chart.py"


def draw(repo, out):
    old = sys.argv
    try:
        sys.argv = ["walls_chart.py", "--repo", str(repo), "--out", str(out)]
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(SCRIPT), run_name="__main__")
    finally:
        sys.argv = old


class WallsChart(unittest.TestCase):
    def test_the_stored_chart(self):
        with tempfile.TemporaryDirectory() as d:
            draw(REPO, Path(d) / "walls.svg")
            self.assertEqual((Path(d) / "walls.svg").read_text(), (REPO / "docs/img/walls.svg").read_text())

    def test_a_disagreeing_table_stops_it(self):
        res = "experiments/2026-11-30-agent-layer/results"
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(REPO / res, Path(d) / res)
            f = Path(d) / res / "2026-12-02-walls-n20-agent.json"
            data = json.loads(f.read_text())
            row = next(k for k in data["table"] if k.endswith(" srt"))
            data["table"][row]["n"] += 1
            f.write_text(json.dumps(data))
            with self.assertRaises(SystemExit):
                draw(d, Path(d) / "walls.svg")


if __name__ == "__main__":
    unittest.main()
