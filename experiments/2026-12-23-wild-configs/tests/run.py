"""python3 -I tests/run.py: the tests of test_publish.py. No network, no Claude Code, no real data."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import test_publish   # noqa: E402

result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromModule(test_publish))
sys.exit(not result.wasSuccessful())
