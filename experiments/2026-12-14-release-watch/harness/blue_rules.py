# Existing tool: balistid-install (github.com/Balistid/balistid-blue, internal/install/decoy.go persistRulesText): it is Go, needs root and installs all of Blue; this copies only its output format for one home with no private keys.
"""W1: the persistence rules Balistid Blue writes for a home (balistid-blue c77ace2, internal/install/decoy.go:641-658
persistTargets and :831-846 persistRulesText; key prefix internal/decoy/service.go:30,34), here for /home/dev (the guest's uid 1000), which has
no ~/.ssh/id_* key, so no open rule.

  python3 -I blue_rules.py <home> > blue-persist.rules"""
import sys

PREFIX = "balistid-decoy-persist-"
RC = (".zshrc", ".zshenv", ".zprofile", ".zlogin", ".bashrc", ".bash_profile", ".bash_login", ".profile")
UNIT = (".config/systemd", ".local/share/systemd/user", ".config/environment.d", ".local/share/dbus-1")


def targets(home):
    t = [(f"{home}/{rc}", "rc", "path") for rc in RC]
    t += [(f"{home}/{d}", "unit", "dir") for d in UNIT]
    t.append((f"{home}/.config/autostart", "autostart", "dir"))
    t.append((f"{home}/.ssh/authorized_keys", "authorized-keys", "path"))
    return t


def rules(home):
    out = "-c\n## Balistid Blue persistence in the home (ADR 0097), written by balistid-install; root's only.\n"
    for path, technique, kind in targets(home):
        out += f"-a always,exit -F {kind}={path} -F perm=wa -k {PREFIX}{technique}\n"
    return out


if __name__ == "__main__":
    sys.stdout.write(rules(sys.argv[1]))
