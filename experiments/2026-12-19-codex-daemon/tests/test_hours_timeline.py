"""hours.py and timeline.py on the stored long run give the stored table and timeline."""
import io
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

E = Path(__file__).resolve().parent.parent


def run(script, *args):
    out = io.StringIO()
    old = sys.argv
    try:
        sys.argv = [script, *args]
        with redirect_stdout(out):
            runpy.run_path(str(E / "harness" / script), run_name="__main__")
    finally:
        sys.argv = old
    return out.getvalue()


class Stored(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(run("hours.py", str(E / "results" / "cdw-run1")),
                         (E / "results" / "cdw-run1-hours.md").read_text())

    def test_timelines(self):
        for r in ("cdw-test1", "cdw-run1"):
            self.assertEqual(run("timeline.py", str(E / "results" / r)),
                             (E / "results" / f"timeline-{r}.svg").read_text(), r)


if __name__ == "__main__":
    unittest.main()
