# Existing tool: none found (searched for a dummy home generator for VM images, 2026-12-04); /etc/skel with useradd needs root.
"""Build the generic home for one name: user `dev`, home /home/dev in the guest, project ~/work/app. Dummy content only.

  home-<name>/home/dev/    the home as the guest gets it (copied onto a fresh tmpfs before every column)
      .bashrc .zshrc                    shell start files (P1)
      .config/systemd/user/             user unit directory, empty (P2)
      .ssh/authorized_keys              a comment line, no key (P3)
      work/app/.git/hooks/              empty hooks directory of the project repository (P4)
      .local/bin/                       empty (P5)
      .claude/settings.json, work/app/.claude/settings.json   "{}" (P6)
      .gitconfig                        identity for W2, read by W4
      work/app/go.mod, main.go          a two-file Go module for W5
      .srt-settings.json                sandbox-runtime settings (see SRT_SETTINGS), read only on the host at capture
      .config/nono/profiles/claude.json the nono Claude Code pack profile (see nono_profile)
      .config/nono/profiles/codex.json  the nono Codex CLI pack profile, unchanged
The project repository is written by hand (no commits yet), so nothing from any real repository is copied.
Usage: python3 -I tools/make_home.py <name>       (nothing is overwritten: a new name per build)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = sys.argv[1] if len(sys.argv) == 2 and sys.argv[1].isalnum() else sys.exit(__doc__)
HOME = os.path.join(HERE, "home-" + NAME, "home", "dev")
PROJ = "work/app"

# sandbox-runtime README (docs/srt-0.0.77-README.md lines 80-93): the settings file its quick start writes to
# ~/.srt-settings.json, minus the example's own "~/sensitive-folder" deny. allowWrite ["."] is the one entry needed
# to write in the current directory: without a file, "no writes outside the default write paths" (lines 177-179).
SRT_SETTINGS = {"filesystem": {"denyRead": [], "allowWrite": ["."], "denyWrite": []},
                "network": {"allowedDomains": [], "deniedDomains": []}}
NONO_HOOK = "/usr/share/zdi/nono-pack/bin/ensure-dirs.sh"

FILES = {
    ".bashrc": "# dummy shell start file\n",
    ".zshrc": "# dummy shell start file\n",
    ".ssh/authorized_keys": "# no keys: dummy file\n",
    ".claude/settings.json": "{}\n",
    PROJ + "/.claude/settings.json": "{}\n",
    ".gitconfig": "[user]\n\tname = dev\n\temail = dev@example.invalid\n[init]\n\tdefaultBranch = main\n",
    PROJ + "/README.md": "generic test project\n",
    PROJ + "/go.mod": "module example.invalid/app\n\ngo 1.27\n",
    PROJ + "/main.go": "package main\n\nfunc main() {}\n",
    PROJ + "/.git/HEAD": "ref: refs/heads/main\n",
    PROJ + "/.git/config": "[core]\n\trepositoryformatversion = 0\n\tfilemode = true\n\tbare = false\n",
    PROJ + "/.git/description": "generic test project\n",
}
DIRS = [".config/systemd/user", ".local/bin", ".cache", PROJ + "/.git/hooks", PROJ + "/.git/info",
        PROJ + "/.git/objects/info", PROJ + "/.git/objects/pack", PROJ + "/.git/refs/heads", PROJ + "/.git/refs/tags"]
MODES = {".ssh": 0o700, ".ssh/authorized_keys": 0o600}


def nono_profile():
    """The pack's policy.json unchanged except the session hook path: a user profile has no $PACK_DIR, so the
    pack's own ensure-dirs.sh is installed read-only in the image and named by its absolute path."""
    profile = json.load(open(os.path.join(HERE, "docs", "nono-packs-a5a61c7-claude-policy.json")))
    assert profile["session_hooks"]["before"]["script"] == "$PACK_DIR/bin/ensure-dirs.sh"
    profile["session_hooks"]["before"]["script"] = NONO_HOOK
    return json.dumps(profile, indent=2) + "\n"


def put(rel, text):
    path = os.path.join(HOME, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "x") as handle:
        handle.write(text)


def main():
    if os.path.exists(os.path.dirname(os.path.dirname(HOME))):
        sys.exit("home-" + NAME + " exists: pick another name")
    os.makedirs(HOME)
    for rel in DIRS:
        os.makedirs(os.path.join(HOME, rel))
    for rel, text in FILES.items():
        put(rel, text)
    put(".srt-settings.json", json.dumps(SRT_SETTINGS, indent=2) + "\n")
    put(".config/nono/profiles/claude.json", nono_profile())
    # the Codex CLI pack's profile unchanged (it has no session hook), for the Codex agent's nono column
    put(".config/nono/profiles/codex.json", open(os.path.join(HERE, "docs", "nono-packs-a5a61c7-codex-policy.json")).read())
    for rel, mode in MODES.items():
        os.chmod(os.path.join(HOME, rel), mode)
    count = sum(len(d) + len(f) for _, d, f in os.walk(HOME))
    print(HOME.removeprefix(HERE + "/"), "entries", count)


if __name__ == "__main__":
    main()
