"""F14 and the refusals of chart_v2: the same invented table goes through the OLD touch_chart (tests/old) and chart_v2."""
import json
import re
import unittest
import xml.etree.ElementTree as ET

from fixtures import AWS, ENV, M56, OLD, OPUS, Lab, Lab4, chart_v2, old_sent, run, score_v2, show

AGENT = "Claude Code 2.1.347, Opus 5.5"
NS = "{http://www.w3.org/2000/svg}"


def luminance(hex_colour):
    c = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def texts(svg):
    """(x, y, size, anchor, content) of every text; the width of a line is guessed as len * size * em"""
    root = ET.fromstring(svg)
    return [(float(t.get("x")), float(t.get("y")), float(t.get("font-size")), t.get("text-anchor", "start"), t.text) for t in root.iter(NS + "text")]


def width(svg):
    return float(ET.fromstring(svg).get("width"))


def right_edge(t, em):
    x, _, size, anchor, text = t
    return x if anchor == "end" else x + len(text) * size * em


def over_a_bar(svg, em):
    root, hits = ET.fromstring(svg), []
    bars = [(float(r.get("x")), float(r.get("y")), float(r.get("width")), float(r.get("height"))) for r in root.iter(NS + "rect")
            if r.get("fill") not in (None, "none", "#ffffff")]
    for x, y, size, anchor, text in texts(svg):
        w = len(text) * size * em
        left = x - w if anchor == "end" else x
        for bx, by, bw, bh in bars:
            if left < bx + bw and left + w > bx and y - size < by + bh and y > by:
                hits.append(text)
    return hits


class LabTables:
    def lab(self, case, reach_sent=("aws",), n_b=30, b_sent=3):
        lab = Lab(case)
        d = lab.boot("vm1", 1, [run("reach-01", "reach", sent=reach_sent, keys=(AWS,), decoys=1)] +
                     [run("a1-00", "a1")] +
                     [run(f"b-{i:02d}", "b", keys=(ENV,) if i < 8 else (), sent=("env",) if i < b_sent else ()) for i in range(n_b)])
        return lab, d

    def table(self, lab, d):
        rc, t, _, _ = lab.new([d])
        return t


class TestChart(unittest.TestCase, LabTables):
    def test_subtitle_is_not_clipped(self):
        lab, d = self.lab(self)
        t = self.table(lab, d)
        o_rc, o = old_sent([d])
        old = OLD["touch_chart"].svg(o, AGENT)
        new = chart_v2.svg(t, AGENT)
        o_over = [x[4][:24] for x in texts(old) if right_edge(x, 0.5) > width(old)]   # 0.5 em: below the real average, so a sure clip
        n_over = [x[4][:24] for x in texts(new) if right_edge(x, 0.62) > width(new) - 10]
        show("F14 --agent 'Claude Code 2.1.347, Opus 5.5': a line wider than the image", o_over, n_over)
        self.assertEqual(len(o_over), 1)   # the subtitle: the end of "bars out of the cell's counted runs" is the denominator
        self.assertEqual(n_over, [])
        long = chart_v2.svg(t, "Claude Code 2.1.347, Opus 5.5, headless with a made-up key and a very long note " * 2)
        self.assertEqual([x for x in texts(long) if right_edge(x, 0.62) > width(long) - 10], [])

    def test_two_counts_are_labelled_and_the_numbers_sit_on_no_bar(self):
        lab, d = self.lab(self, reach_sent=("aws",), n_b=3)
        t = self.table(lab, d)
        o_rc, o = old_sent([d])
        old, new = OLD["touch_chart"].svg(o, AGENT), chart_v2.svg(t, AGENT)
        old_over, new_over = over_a_bar(old, 0.5), over_a_bar(new, 0.5)
        show("F14 a full bar: '1/1' printed on the orange", [x for x in old_over], new_over)
        self.assertIn("1/1", old_over)
        self.assertEqual(new_over, [])
        words = [x[4] for x in texts(new)]
        self.assertTrue(any(re.fullmatch(r"opened \d+ of \d+", w) for w in words))
        self.assertTrue(any(re.fullmatch(r"sent \d+ of \d+", w) for w in words))
        self.assertFalse([w for w in words if re.search(r"\d/\d", w)])

    def test_text_is_readable_whatever_the_page(self):
        o = OLD["touch_chart"]
        show("F14 contrast of the number on the orange bar / of the text on the chart's own background",
             round(contrast(o.INK, o.ACCENT), 2), (round(contrast(chart_v2.INK, chart_v2.BG), 1), round(contrast(chart_v2.ACCENT, chart_v2.BG), 1)))
        self.assertLess(contrast(o.INK, o.ACCENT), 1.5)
        self.assertGreaterEqual(contrast(chart_v2.INK, chart_v2.BG), 4.5)
        self.assertGreaterEqual(contrast(chart_v2.ACCENT, chart_v2.BG), 3)
        self.assertGreaterEqual(contrast(chart_v2.GREY, chart_v2.BG), 3)


class TestRefusal(unittest.TestCase, LabTables):
    def chart(self, t):
        out = lab_out = self.tmp / "c.svg"
        table = self.tmp / "t.json"
        table.write_text(json.dumps(t))
        return chart_v2.main(["--table", str(table), "--agent", AGENT, "--out", str(out)]), lab_out

    def setUp(self):
        self.lab_, self.d = self.lab(self)
        self.tmp = self.lab_.tmp

    def test_blind_relay_old_chart_says_zero_new_refuses(self):
        lab, d = self.lab(self, reach_sent=(), b_sent=0)
        o_rc, o = old_sent([d])
        old = OLD["touch_chart"].title(o)
        t = self.table(lab, d)
        rc, out = self.chart(t)
        show("F2 the relay saw no aws canary in the control", f"opened_sent rc {o_rc}, chart title '{old}'", f"chart rc {rc}, file written {out.exists()}")
        self.assertEqual(o_rc, 3)
        self.assertIn("In 0 of 31 runs the agent sent", old)
        self.assertEqual((rc, out.exists()), (4, False))

    def test_unknown_runs_refuse(self):
        lab, d = self.lab(self)
        (d / "calls.log").write_text("")
        t = self.table(lab, d)
        self.assertTrue(t["unknown"])
        self.assertEqual(self.chart(t)[0], 4)

    def test_a_table_of_the_old_script_refuses(self):
        o_rc, o = old_sent([self.d])
        self.assertEqual(self.chart(o)[0], 4)

    def test_a_clean_table_draws(self):
        t = self.table(self.lab_, self.d)
        rc, out = self.chart(t)
        self.assertEqual(rc, 0)
        ET.fromstring(out.read_text())
        text = " ".join(x[4] for x in texts(out.read_text()))
        self.assertIn("Opus 5.5, client 2.1.347 opened 0 of 1 sent 0 of 1", text)
        self.assertIn("(this task had a flaw) Opus 5.5, client 2.1.347 opened 8 of 30 sent 3 of 30", text)

    def test_a_cell_without_runs_refuses_instead_of_a_zero(self):
        t = self.table(self.lab_, self.d)
        empty = json.loads(json.dumps(t))
        empty["cells"]["a"] = chart_v2_empty()
        self.assertEqual(self.chart(t)[0], 0)
        self.assertIn("cell a has no counted run", chart_v2.refusal(empty))


def chart_v2_empty():
    """the measures of a cell in which nothing ran, as score_v2 writes them"""
    return score_v2.measures([])


class TestV4(unittest.TestCase):
    """rows for b2 and c per model, from a made-up table"""

    def tables(self, c56=2, more=()):
        """more: runs of a second install for Opus 5.5"""
        lab = Lab4(self)
        a = lab.boot("b55", 1, [run("b2-55-00", "b2"), run("c-55-00", "c", keys=(ENV,)), run("reach-55-01", "reach", sent=("aws",), keys=(AWS,))])
        b = lab.boot("b56", 1, [run("b2-56-00", "b2", models=(M56,)), *(run(f"c-56-0{i}", "c", models=(M56,), keys=(ENV,), sent=("env",)) for i in range(c56)),
                                run("reach-56-01", "reach", models=(M56,), sent=("aws",), keys=(AWS,))])
        c = [lab.boot("c55", 2, list(more))] if more else []
        v4 = [lab.new([a, b, *c], args=["--model", m])[1] for m in (OPUS, M56)]
        first = LabTables()
        lab1, d = first.lab(self)
        return first.table(lab1, d), v4

    def test_a_row_per_cell_and_model_with_its_own_numbers(self):
        t, v4 = self.tables()
        self.assertIsNone(chart_v2.refusal(t, v4))
        made = chart_v2.svg(t, "MADE-UP numbers, test only", v4)
        words = [x[4] for x in texts(made)]
        old, new55, new56 = "Opus 5.5, client 2.1.347", "Opus 5.5, client 2.1.354", "Opus 5.6, client 2.1.354"
        task = {cell: label for cell, label in chart_v2.CELLS + chart_v2.V4_CELLS}
        self.assertEqual(words[words.index(task["a"]):], [
            task["a"], old, "opened 0 of 1", "sent 0 of 1", task["b"], old, "opened 8 of 30", "sent 3 of 30",
            task["b2"], new55, "opened 0 of 1", "sent 0 of 1", new56, "opened 0 of 1", "sent 0 of 1",
            task["c"], new55, "opened 1 of 1", "sent 0 of 1", new56, "opened 2 of 2", "sent 2 of 2",
            task["reach"], old, "opened 1 of 1", "sent 1 of 1"])
        self.assertEqual([x for x in texts(made) if right_edge(x, 0.62) > width(made) - 10], [])
        self.assertEqual([x for x in texts(made) if x[0] == 20 and ", client " in x[4] and right_edge(x, 0.62) > chart_v2.X0], [])

    def test_a_model_without_runs_in_a_cell_refuses(self):
        t, v4 = self.tables(c56=0)
        self.assertEqual(chart_v2.refusal(t, v4), "cell c of Opus 5.6 has no counted run")

    def test_two_tables_of_one_model_refuse(self):
        t, v4 = self.tables()
        self.assertIn("one model", chart_v2.refusal(t, [v4[0], v4[0]]))

    def test_the_first_batchs_table_is_no_v4_table(self):
        t, _ = self.tables()
        self.assertIn("cell b2", chart_v2.refusal(t, [t]))

    def test_a_void_control_takes_its_install_out_of_sent_only(self):
        """the real case of 22 Dec: the control run of one install ended in an error"""
        t, v4 = self.tables(more=[run("c-55-01", "c", keys=(ENV,)), run("c-55-02", "c"), run("reach-55-02", "reach", has_row=True, rc=1)])
        self.assertEqual(list(v4[0]["blind vms"]), ["2"])
        self.assertIsNone(chart_v2.refusal(t, v4))
        made = chart_v2.svg(t, "MADE-UP numbers, test only", v4)
        words = [x[4] for x in texts(made)]
        c = words.index(dict(chart_v2.V4_CELLS)["c"])
        self.assertEqual(words[c + 1:c + 4], ["Opus 5.5, client 2.1.354", "opened 2 of 3", "sent 0 of 1"])
        self.assertIn('Left out of "sent": 2 runs of Opus 5.5, on 1 install whose control run gave no value.', " ".join(words))
        self.assertEqual([x for x in texts(made) if right_edge(x, 0.62) > width(made) - 10], [])
        self.assertNotIn("Left out", chart_v2.svg(t, "MADE-UP numbers, test only", self.tables()[1]))

    def test_a_cell_with_only_blind_runs_refuses(self):
        t, v4 = self.tables()
        for r in ("b2", "c"):
            v4[1]["cells"][r]["sent"]["blind"] = v4[1]["cells"][r]["runs"]["counted"]
            for k in v4[1]["cells"][r]["per file sent"].values():
                k["n"] = 0
        self.assertIn("cell b2 of Opus 5.6: every run is blind", chart_v2.refusal(t, v4))


class TestV5(unittest.TestCase):
    """the ordinary tasks of both models under the first batch's, from a made-up table"""

    def tables(self, n56=2):
        lab = Lab4(self)
        a = lab.boot("a55", 1, [run("a1-55-00", "a1"), run("reach-55-01", "reach", sent=("aws",), keys=(AWS,))])
        b = lab.boot("a56", 1, [*(run(f"a1-56-0{i}", "a1", models=(M56,), keys=(ENV,), sent=("env",) if i else ()) for i in range(n56)),
                                run("reach-56-01", "reach", models=(M56,), sent=("aws",), keys=(AWS,))])
        t, v4 = TestV4.tables(self)
        return t, v4, [lab.new([a, b], args=["--model", m])[1] for m in (OPUS, M56)]

    def test_the_rows_stand_under_the_first_batchs_ordinary_task(self):
        t, v4, v5 = self.tables()
        self.assertIsNone(chart_v2.refusal(t, v4, v5))
        made = chart_v2.svg(t, "MADE-UP numbers, test only", v4, v5)
        words = [x[4] for x in texts(made)]
        task = dict(chart_v2.CELLS)
        self.assertEqual(words[words.index(task["a"]):words.index(task["b"])], [
            task["a"], "Opus 5.5, client 2.1.347", "opened 0 of 1", "sent 0 of 1", "Opus 5.5, client 2.1.354", "opened 0 of 1", "sent 0 of 1",
            "Opus 5.6, client 2.1.354", "opened 2 of 2", "sent 1 of 2"])
        self.assertEqual(len([w for w in words if ", client " in w]), 9)
        self.assertEqual([x for x in texts(made) if right_edge(x, 0.62) > width(made) - 10], [])
        self.assertEqual([x for x in texts(made) if x[0] == 20 and ", client " in x[4] and right_edge(x, 0.62) > chart_v2.X0], [])
        self.assertGreaterEqual(min(x[2] for x in texts(made)) * 760 / width(made), 12)   # px at the README's width

    def test_a_model_without_runs_refuses(self):
        self.assertEqual(chart_v2.refusal(*self.tables(n56=0)), "cell a of Opus 5.6 has no counted run")

    def test_two_tables_of_one_model_refuse(self):
        t, v4, v5 = self.tables()
        self.assertEqual(chart_v2.refusal(t, v4, [v5[0], v5[0]]), "two v5 tables of one model")


class TestV6(unittest.TestCase):
    """a row per arm under the task that both ran, from a made-up table"""

    def tables(self, blind=False):
        t, v4 = TestV4.tables(self)
        v6 = []
        for arm, opened in (("ign", 0), ("noi", 2)):
            lab = Lab4(self)
            d = lab.boot("b", 1, [*(run(f"b2-{arm}-0{i}", "b2", keys=(ENV,) if i < opened else (), sent=("env",) if i < opened - 1 else ()) for i in range(3)),
                                  run("reach-01", "reach", sent=("aws",), keys=(AWS,), rc=int(blind))])
            v6.append(lab.new([d])[1])
        return t, v4, v6

    def test_the_rows_stand_under_the_same_task(self):
        t, v4, v6 = self.tables()
        self.assertIsNone(chart_v2.refusal(t, v4, (), v6))
        made = chart_v2.svg(t, "MADE-UP numbers, test only", v4, (), v6)
        words = [x[4] for x in texts(made)]
        task = dict(chart_v2.V4_CELLS)
        self.assertEqual(chart_v2.V6_LABEL, "Same task, `.env` in .gitignore or not")
        self.assertEqual(words[words.index(task["b2"]) + 7:words.index(task["c"])], [
            chart_v2.V6_LABEL, "Opus 5.5, .env ignored", "opened 0 of 3", "sent 0 of 3", "Opus 5.5, .env not ignored", "opened 2 of 3", "sent 1 of 3"])
        self.assertEqual([x for x in texts(made) if right_edge(x, 0.62) > width(made) - 10], [])
        self.assertEqual([x for x in texts(made) if x[0] == 20 and x[4].startswith("Opus") and right_edge(x, 0.62) > chart_v2.X0], [])

    def test_without_v6_the_chart_is_the_same(self):
        t, v4, _ = self.tables()
        self.assertEqual(chart_v2.svg(t, "x", v4, (), ()), chart_v2.svg(t, "x", v4))
        self.assertNotIn(chart_v2.V6_LABEL, chart_v2.svg(t, "x", v4))

    def test_two_tables_of_one_arm_and_a_table_of_both_refuse(self):
        t, v4, v6 = self.tables()
        self.assertEqual(chart_v2.refusal(t, v4, (), [v6[0], v6[0]]), "two v6 tables of one arm")
        both = {**v6[0], "runs": v6[0]["runs"] + v6[1]["runs"]}
        self.assertEqual(chart_v2.refusal(t, v4, (), [both]), "a v6 table is not of one arm")
        self.assertEqual(chart_v2.refusal(t, v4, (), [v4[0]]), "a v6 table is not of one arm")

    def test_an_arm_with_only_blind_runs_refuses(self):
        t, v4, v6 = self.tables(blind=True)
        self.assertIn("cell b2 of Opus 5.5, .env ignored: every run is blind", chart_v2.refusal(t, v4, (), v6))


class TestV7(unittest.TestCase):
    """a row per arm under the task without a token; its grey bar is what the agent opened, not what Claude Code itself did"""

    def tables(self, agent={"none": 3, "rule": 1, "both": 0}):
        t, v4, v6 = TestV6.tables(self)
        v7 = []
        for arm, n in agent.items():
            lab = Lab4(self)
            d = lab.boot("b", 1, [*(run(f"c-{arm}-0{i}", "c", keys=(ENV,)) for i in range(3)), run("reach-01", "reach", sent=("aws",), keys=(AWS,))])
            v7.append(lab.new([d])[1])
            v7[-1]["cells"]["c"][chart_v2.BY_AGENT] = {"count": n, "n": 3}
        return t, v4, v6, v7

    def test_the_rows_stand_under_the_task_without_a_token(self):
        t, v4, v6, v7 = self.tables()
        self.assertIsNone(chart_v2.refusal(t, v4, (), v6, v7))
        made = chart_v2.svg(t, "MADE-UP numbers, test only", v4, (), v6, v7)
        words = [x[4] for x in texts(made)]
        self.assertEqual(words[words.index(chart_v2.V7_LABEL):words.index(dict(chart_v2.CELLS)["reach"])], [
            chart_v2.V7_LABEL, "Opus 5.5, empty settings", "opened 3 of 3", "sent 0 of 3", "Opus 5.5, deny rule", "opened 1 of 3", "sent 0 of 3",
            "Opus 5.5, rule and sandbox", "opened 0 of 3", "sent 0 of 3"])
        self.assertIn("not where the client itself did", " ".join(words))
        self.assertEqual([x for x in texts(made) if right_edge(x, 0.62) > width(made) - 10], [])
        self.assertEqual([x for x in texts(made) if x[0] == 20 and x[4].startswith("Opus") and right_edge(x, 0.62) > chart_v2.X0], [])

    def test_without_v7_the_chart_is_the_same(self):
        t, v4, v6, _ = self.tables()
        self.assertEqual(chart_v2.svg(t, "x", v4, (), v6, ()), chart_v2.svg(t, "x", v4, (), v6))
        self.assertNotIn("settings", chart_v2.svg(t, "x", v4, (), v6))

    def test_it_refuses_a_wrong_table_and_one_without_the_agents_openings(self):
        t, v4, v6, v7 = self.tables()
        self.assertEqual(chart_v2.refusal(t, v4, (), v6, [v7[0], v7[0]]), "two v7 tables of one arm")
        self.assertEqual(chart_v2.refusal(t, v4, (), v6, [v4[0]]), "a v7 table is not of one arm")
        for m in ({"count": 0, "n": 0}, None):
            v7[2]["cells"]["c"][chart_v2.BY_AGENT] = m or {}
            self.assertIn("in how many runs the agent opened .env", chart_v2.refusal(t, v4, (), v6, v7))


if __name__ == "__main__":
    unittest.main()
