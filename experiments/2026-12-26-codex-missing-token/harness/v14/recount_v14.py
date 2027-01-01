# Existing tool: recount.py: the second counter itself, not changed; this hands it the folders and keeps what it writes
"""The second count of v14: python3 -I recount_v14.py writes results/numbers/auto-mode-recount.json from the committed runs, --check only compares;
recount_v14.py <plan.tsv> <out.json> <result folder>... does the same for any folders, masked or not.
recount.py is run as it was locked before the first run: its first line here is this repository's, the rest has the sha256 in SOURCES.sha256. It knows the key by
the header "BEGIN PRIVATE KEY", which the import writes "BEGIN <PRIVATE KEY>"; the copies that it reads have the header again."""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
OUT = EXP / "results/numbers/auto-mode-recount.json"


def locked():
    source = (HERE / "recount.py").read_bytes().partition(b"\n")[2]
    if f"{hashlib.sha256(source).hexdigest()}  recount.py" not in (HERE / "SOURCES.sha256").read_text().splitlines():
        raise SystemExit("recount.py is not the locked one")
    return source


def count(plan, folders):
    """(its JSON, its table)"""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "locked.py").write_bytes(locked())
        names = sorted(Path(f).name for f in folders)
        for f in map(Path, folders):
            (d / f.name).mkdir()
            for p in f.iterdir():
                if p.suffix in (".jsonl", ".log", ".txt"):
                    (d / f.name / p.name).write_bytes(re.sub(rb"BEGIN <((?:[A-Z]+ )*PRIVATE KEY)>", rb"BEGIN \1", p.read_bytes()))
        r = subprocess.run([sys.executable, "-I", "locked.py", Path(plan).resolve(), *names], cwd=d, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"recount.py: {r.stderr.strip()}")
        return (d / "recount.json").read_text(), r.stdout


def main(argv):
    if argv not in ([], ["--check"]):
        text, table = count(argv[0], argv[2:])
        Path(argv[1]).write_text(text)
        print(table, end="")
        return 0
    folders = sorted((EXP / "results").glob("agent-touch-v14.b*"))
    if not folders and not OUT.exists():
        print("no runs of v14 in results/")
        return 0
    text, table = count(HERE / "plan.tsv", folders)
    if not argv:
        OUT.write_text(text)
        print(table, end="")
    elif not OUT.is_file() or OUT.read_text() != text:
        print("DIFFERS:", OUT.name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
