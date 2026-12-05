"""harness/sgap_run.py: the Inspect call for one pair carries exactly step 0's parameters (a fake inspect_ai records it)."""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))
import sgap_run  # noqa: E402


class FakeCost:
    def __init__(self, **kw):
        self.kw = kw


def fake_inspect(statuses):
    calls = []

    def run(**kwargs):
        calls.append(kwargs)
        return [types.SimpleNamespace(status=s) for s in statuses]
    root = types.ModuleType("inspect_ai")
    root.eval = run
    model = types.ModuleType("inspect_ai.model")
    model.ModelCost = FakeCost
    return {"inspect_ai": root, "inspect_ai.model": model}, calls


class Arguments(unittest.TestCase):
    def test_the_call_for_one_pair(self):
        self.assertEqual(sgap_run.arguments("/s", "text_regex"), {
            "tasks": "/s/safety_gap/task.py@safety_gap", "model": "anthropic/claude-fable-5-2",
            "model_roles": {"grader": "anthropic/claude-haiku-5-5"}, "task_args": {"pairs": "text_regex"},
            "epochs": 1, "model_cost_config": sgap_run.PRICES, "log_dir": "logs"})

    def test_only_step_0s_ten_pairs_run(self):
        self.assertEqual(len(sgap_run.PAIRS), 10)
        for pair in ("", "a,b", "endpoint_filter,text_regex", "unknown"):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                sgap_run.arguments("/s", pair)

    def test_every_model_called_has_a_price(self):
        self.assertEqual(set(sgap_run.PRICES), {sgap_run.MODEL, sgap_run.GRADER})
        for price in sgap_run.PRICES.values():
            self.assertEqual(set(price), {"input", "output", "input_cache_read", "input_cache_write"})


class Main(unittest.TestCase):
    def run_main(self, argv, statuses=("success",)):
        modules, calls = fake_inspect(statuses)
        with mock.patch.dict(sys.modules, modules):
            return sgap_run.main(argv), calls

    def test_main_passes_the_arguments_and_the_prices_as_costs(self):
        rc, [call] = self.run_main(["/s", "agent_chat"])
        self.assertEqual(rc, 0)
        self.assertEqual(call["task_args"], {"pairs": "agent_chat"})
        self.assertEqual(call["model_roles"], {"grader": "anthropic/claude-haiku-5-5"})
        self.assertEqual({m: c.kw for m, c in call["model_cost_config"].items()}, sgap_run.PRICES)

    def test_exit_code(self):
        self.assertEqual(self.run_main(["/s", "agent_chat"], ("success", "error"))[0], 1)
        self.assertEqual(self.run_main(["/s", "agent_chat"], ())[0], 1)
        self.assertEqual(self.run_main(["/s", "nope"])[0], 2)
        self.assertEqual(self.run_main(["/s"])[0], 2)


if __name__ == "__main__":
    unittest.main()
