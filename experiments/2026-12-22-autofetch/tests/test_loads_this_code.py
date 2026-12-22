import unittest
from fixture import *


class WhichCode(unittest.TestCase):
    def test_the_modules_under_test_are_the_ones_in_score(self):
        import evaluate, integrity, table
        for m in (evaluate, integrity, table):
            self.assertEqual(Path(m.__file__).resolve().parent, SCORE, m)


if __name__ == "__main__":
    unittest.main()
