import unittest
from fixture import *
import table


def r(files, tags="2.1.354", restart="2.1.352"):
    return {"state": "ok", "reasons": [], "cell": {"version": "2.1.352"}, "versions": {"restart": restart}, "tags": {"latest": tags},
            "files": files, "baseline_ok": True, "baseline_why": ""}


def binary(version, appeared="session-or-idle"):
    return {"kind": "elf", "size": 320 << 20, "origin": "downloaded", "path": "/home/dev/.local/share/claude/versions/" + version,
            "appeared": appeared, "vendor": version}


class PredictionsTwoAndThreeBothWays(unittest.TestCase):
    def test_a_2_1_354_binary_fails_the_word_for_word_prediction_and_meets_the_dist_tag_one(self):
        x = r([binary("2.1.354")])
        self.assertEqual(table.claude_pred(x, "2.1.353", "x", "/versions/")[0][0], table.F)
        self.assertEqual(table.claude_pred(x, "2.1.354", "x", "/versions/")[0][0], table.T)

    def test_a_binary_that_appears_only_at_the_restart_is_not_in_session_or_idle(self):
        x = r([binary("2.1.354", appeared="restart")])
        self.assertEqual(table.claude_pred(x, "2.1.354", "x", "/versions/")[0][0], table.F)

    def test_unknown_version_cannot_be_decided(self):
        f = binary("2.1.354"); f["vendor"] = None
        self.assertEqual(table.claude_pred(r([f]), "2.1.353", "x", "/versions/")[0][0], table.U)

    def test_a_cell_that_has_not_run_is_not_run_yet(self):
        self.assertEqual(table.claude_pred(None, "2.1.353", "x", "/versions/")[0][0], table.N)
        self.assertEqual(table.self_download(None)[0], table.N)
        self.assertEqual(table.self_download({"state": "invalid", "reasons": ["x"]})[0], table.U)


if __name__ == "__main__":
    unittest.main()
