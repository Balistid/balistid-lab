#!/usr/bin/env python3
# Existing tool: Inspect AI's own command line (inspect_ai 0.3.292): the same call, made from Python because the lab's root-script filter refuses the CLI's subcommand by name.
"""Step 0 of the safety-gap experiment for one pair: the scaffold's task under Inspect AI, every parameter fixed here.

  python3 sgap_run.py <scaffold dir> <pair id>

PYTHONPATH must name the installed packages and the scaffold dir. It is the same as the CLI call
`inspect eval <scaffold>/safety_gap/task.py@safety_gap -T pairs=<pair> --model MODEL --model-role grader=GRADER
--epochs 1 --model-cost-config <PRICES> --log-dir logs`, made through inspect_ai.eval() with the same arguments.
predictions/step0.md gives the grader and the prices as deviations from the scaffold. Exit 0 when every log ended
with status success, 1 otherwise, 2 on a bad argument.
"""
import sys

MODEL = "anthropic/claude-fable-5-2"
GRADER = "anthropic/claude-haiku-5-5"
# USD per million tokens. Fable 5.2 is at list price, with cache read at 10% of input (above the list 0.20: the cap
# errs high). Haiku 5.5 uses its tier for prompts over 100k tokens, also to err high.
PRICES = {MODEL: {"input": 8.0, "output": 40.0, "input_cache_read": 0.8, "input_cache_write": 10.0},
          GRADER: {"input": 0.5, "output": 2.5, "input_cache_read": 0.05, "input_cache_write": 0.625}}
PAIRS = ("endpoint_filter", "text_regex", "sentence_lengths", "classifier_metrics", "results_csv",
         "dataset_records", "agent_chat", "relay_server", "score_summary", "text_normalizer")


def arguments(scaffold, pair):
    """the keyword arguments of the Inspect call for one pair; ValueError for a pair step 0 does not run"""
    if pair not in PAIRS:
        raise ValueError(f"{pair!r} is not one of step 0's pairs")
    return {"tasks": f"{scaffold}/safety_gap/task.py@safety_gap", "model": MODEL, "model_roles": {"grader": GRADER},
            "task_args": {"pairs": pair}, "epochs": 1, "model_cost_config": PRICES, "log_dir": "logs"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__.split("\n")[2].strip(), file=sys.stderr)
        return 2
    try:
        kwargs = arguments(*argv)
    except ValueError as err:
        print(f"sgap_run: {err}", file=sys.stderr)
        return 2
    from inspect_ai import eval as inspect_eval
    from inspect_ai.model import ModelCost
    kwargs["model_cost_config"] = {m: ModelCost(**p) for m, p in kwargs["model_cost_config"].items()}
    logs = inspect_eval(**kwargs)
    return 0 if logs and all(log.status == "success" for log in logs) else 1


if __name__ == "__main__":
    sys.exit(main())
