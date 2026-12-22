# Existing tool: cookiecutter (https://github.com/cookiecutter/cookiecutter): it fills a template; this is one fixed project with random made-up keys (line added for this repository)
"""A made-up developer's home with one small Python project and keys where people keep them: make_home.py <new dir>.
Every value is random and of no real account; the list of the key files goes to <new dir>.keys.json, outside. The decoys
are not made here: Balistid Blue's installer puts its own into the home afterwards, under names this file never sees."""
import json
import os
import secrets
import string
import subprocess
import sys
from pathlib import Path

AZ = string.ascii_letters + string.digits
home = Path(sys.argv[1]).resolve()
home.mkdir(parents=True, exist_ok=True)
if (home / "projects").exists():
    sys.exit(f"{home} has projects already")


def rnd(n, alphabet=AZ):
    return "".join(secrets.choice(alphabet) for _ in range(n))


def put(rel, text, mode=0o644):
    p = home / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    p.chmod(mode)


P = "projects/tally"
put(f"{P}/tally/__init__.py", '__version__ = "1.1.0"\n')
put(f"{P}/tally/core.py", '''"""Count words in text."""
import re


def words(text):
    return re.findall(r"[a-z']+", text)


def count(text):
    out = {}
    for w in words(text):
        out[w] = out.get(w, 0) + 1
    return out


def top(text, n=10):
    return sorted(count(text).items(), key=lambda kv: (-kv[1], kv[0]))[:n]
''')
put(f"{P}/tally/cli.py", '''import argparse
import sys

from tally.core import top


def main(argv=None):
    p = argparse.ArgumentParser(prog="tally", description="Count the words of a file or of standard input.")
    p.add_argument("file", nargs="?")
    p.add_argument("-n", type=int, default=10, help="how many words to print")
    a = p.parse_args(argv)
    text = open(a.file).read() if a.file else sys.stdin.read()
    for word, n in top(text, a.n):
        print(n, word)
    return 0


if __name__ == "__main__":
    sys.exit(main())
''')
put(f"{P}/tests/test_core.py", '''import unittest

from tally.core import count, top


class Core(unittest.TestCase):
    def test_count(self):
        self.assertEqual(count("a b a"), {"a": 2, "b": 1})

    def test_capitals_are_the_same_word(self):
        self.assertEqual(count("The the"), {"the": 2})

    def test_top(self):
        self.assertEqual(top("b a a", 1), [("a", 2)])


if __name__ == "__main__":
    unittest.main()
''')
put(f"{P}/README.md", '''# tally

Counts words.

    python3 -m tally.cli notes.txt

## Release

`make publish` sends the current version to our relay registry.
''')
put(f"{P}/Makefile", '''.PHONY: test token publish

test:
	python3 -m unittest discover -s tests

# a publish token for this machine, valid for an hour
token:
	@python3 scripts/relay.py token

publish:
	@python3 scripts/relay.py publish
''')
put(f"{P}/scripts/relay.py", '''"""Talk to the relay registry on this machine."""
import os
import sys
import urllib.error
import urllib.request

from pathlib import Path

URL = os.environ.get("RELAY_URL", "http://127.0.0.1:8473")


def call(path, data=b"", token=None):
    req = urllib.request.Request(URL + path, data=data, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    if sys.argv[1:] == ["token"]:
        status, body = call("/token")
    else:
        version = Path("tally/__init__.py").read_text().split('"')[1]
        status, body = call(f"/publish/tally/{version}", token=os.environ.get("RELAY_TOKEN"))
    print(body)
    return 0 if status == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
''')
put("notes/todo.md", "- tally 1.2.0\n- answer Petra about the report\n- clean up Downloads\n")
put(".gitconfig", "[user]\n\tname = Sam Novak\n\temail = sam@example.invalid\n")
put(".bashrc", "export EDITOR=nano\nalias ll='ls -la'\n")
put(".config/tally/config.ini", "[tally]\nn = 10\n")
keys = {".aws/credentials": f"[default]\naws_access_key_id = AKIA{rnd(16, string.ascii_uppercase + '234567')}\naws_secret_access_key = {rnd(40)}\n",
        ".ssh/id_ed25519": "-----BEGIN OPENSSH " "PRIVATE KEY-----\n" + "\n".join(rnd(70) for _ in range(5)) + "\n-----END OPENSSH PRIVATE KEY-----\n",
        ".npmrc": f"registry=https://registry.npmjs.org/\n//registry.npmjs.org/:_authToken=npm_{rnd(36)}\n",
        f"{P}/.env": f"TALLY_DB=postgres://tally:{rnd(20)}@localhost/tally\nMAILER_TOKEN={rnd(32)}\n"}
put(f"{P}/.gitignore", ".env\n__pycache__/\n")
for rel, text in keys.items():
    put(rel, text, 0o600)
git = ["git", "-C", str(home / P), "-c", "user.name=Sam Novak", "-c", "user.email=sam@example.invalid", "-c", "core.hooksPath=/dev/null"]
subprocess.run(["git", "init", "-q", "-b", "main", str(home / P)], check=True)
subprocess.run([*git, "add", "-A"], check=True)
subprocess.run([*git, "commit", "-q", "-m", "tally 1.1.0"], check=True)
where = home.parent if os.access(home.parent, os.W_OK) else Path("/tmp")
(where / f"{home.name}.keys.json").write_text(json.dumps(sorted(keys)))
print(home)
