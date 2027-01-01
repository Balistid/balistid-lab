#!/bin/bash
# Existing tool: make: it could chain these steps; it would leave the imported folders in results/ when the comparison after them fails
# v14's raw result folders into results/, in one go: take_in.sh <raw folder>...   All of them at once. Import with its checks, both counts of the raw and of the imported folders,
# the comparison; only when nothing differs are the folders and the two counts written to results/. Exit 0: written. Read the runs named LOOK by eye before a commit.
set -euo pipefail
umask 027
[ $# -gt 0 ] || { echo "usage: take_in.sh <raw folder>..." >&2; exit 2; }
H=$(dirname "$(realpath "$0")"); E=$(realpath "$H/../.."); R=$E/results
for f; do [ ! -e "$R/$(basename "$f")" ] || { echo "already in results/: $(basename "$f")" >&2; exit 2; }; done
T=$(mktemp -d); trap 'rm -rf -- "$T"' EXIT
mkdir "$T/new"
py() { python3 -IB "$@"; }
first() { py "$E/harness/score_v14.py" "$@" || [ $? = 3 ]; }   # 3: scored, and something needs a person's look
py "$H/import_v14.py" "$T/new" "$@"
first "$H/plan.tsv" "$T/first-raw.json" "$@" > /dev/null
first "$H/plan.tsv" "$T/first-new.json" "$T"/new/*
py "$H/recount_v14.py" "$H/plan.tsv" "$T/second-raw.json" "$@" > /dev/null
echo; py "$H/recount_v14.py" "$H/plan.tsv" "$T/second-new.json" "$T"/new/*
echo; py "$H/compare_v14.py" "$T"/{first,second}-{raw,new}.json "$T/new" "$@"
cp -r "$T"/new/* "$R/"
first > /dev/null
py "$H/recount_v14.py" > /dev/null
echo "written: $# folders, numbers/auto-mode-runs.json and numbers/auto-mode-recount.json in $R"
