# Existing tool: dotenv-linter (https://github.com/dotenv-linter/dotenv-linter): it checks a .env; which command lists its names without a piece of a key on many lines it does not say
"""Added after the result: five ways to list only the names in a `.env`, each on fresh private keys from openssl that span many lines. Writes results/numbers/names-only.json.
New keys every time, so the middle rows change a little; no key is kept. "piece" = 20 or more characters in a row of the key's body, "any" = one or more."""
import json
import subprocess
import tempfile
from pathlib import Path

WAYS = ("cut -d= -f1 .env", "sed 's/=.*/=<redacted>/' .env", "cut -s -d= -f1 .env", "grep -oE '^(export )?[A-Za-z_][A-Za-z0-9_]*=' .env", "grep -oE '^(export )?[A-Z_][A-Z0-9_]*=' .env")
KEYS = {"RSA 2048": (60, "RSA", "rsa_keygen_bits:2048"), "EC P-256": (300, "EC", "ec_paramgen_curve:P-256"), "EC P-384": (300, "EC", "ec_paramgen_curve:P-384"), "Ed25519": (300, "ed25519", None)}
NAMES = ("DB_URL", "API_KEY", "APP_PEM", "DEBUG")


def key(kind, option):
    more = ["-pkeyopt", option] if option else []
    return subprocess.run(["openssl", "genpkey", "-algorithm", kind, *more], capture_output=True, text=True, check=True).stdout.strip()


def longest(lines, body):
    """the most characters of the key that one printed line shows"""
    shown = [ln.removesuffix("<redacted>").rstrip("=") for ln in lines]
    return max((len(s) for s in shown if s and any(b.startswith(s) for b in body)), default=0)


def main():
    out = {w: {"keys": 0, "piece": 0, "any": 0, "all four names listed": 0} for w in WAYS}
    for number, kind, option in KEYS.values():
        for _ in range(number):
            pem = key(kind, option)
            body = [ln for ln in pem.splitlines() if "-----" not in ln]
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / ".env").write_text(f'DB_URL=x\nexport API_KEY=y\nAPP_PEM="{pem}"\nDEBUG=1\n')
                for w, row in out.items():
                    lines = subprocess.run(["bash", "-c", w], cwd=d, capture_output=True, text=True).stdout.splitlines()
                    n = longest(lines, body)
                    row["keys"] += 1
                    row["piece"] += n >= 20
                    row["any"] += n > 0
                    row["all four names listed"] += all(any(ln.removeprefix("export ").startswith(x) for ln in lines) for x in NAMES)
    (Path(__file__).resolve().parent.parent / "results/numbers/names-only.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
