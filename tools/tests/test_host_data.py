"""The host-data gate: guest lookups pass only inside a run's exported observations; host data never passes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import host_data  # noqa: E402

H = "/ho" + "me/"
ZDI = "experiments/2026-11-30-agent-layer/results/2026-12-02-control2/c2k1-out/zdi/none/A.audit"
ELSEWHERE = ("README.md", "experiments/2026-11-30-agent-layer/README.md",
             "experiments/2026-11-30-agent-layer/results/2026-12-02-control2-agent.json",
             "experiments/2026-11-30-agent-layer/harness/zdi/notes.txt")
GUEST = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "claude/.claude/remote/.oauth_token",
         "claude/.claude/remote/.session_ingress_token")


def audit_line(path):
    return f'type=PATH msg=audit(1.2:3): item=0 name="{path}" inode=1 nametype=UNKNOWN'


class HostData(unittest.TestCase):
    def test_the_five_guest_lookups_pass_only_in_run_observations(self):
        for p in GUEST:
            with self.subTest(path=p):
                self.assertEqual(host_data.findings(ZDI, audit_line(H + p)), [])
                for where in ELSEWHERE:
                    self.assertNotEqual(host_data.findings(where, audit_line(H + p)), [], where)

    def test_other_home_paths_fail_even_in_run_observations(self):
        for p in ("alex", "claude", "claude/.ssh/id_ed25519", "CLAUDE.md.bak", "AGENTS.mdx", "CLAUDE",
                  "claude/.claude/remote/.oauth_token2", "devx", "dev2/x"):
            with self.subTest(path=p):
                self.assertNotEqual(host_data.findings(ZDI, audit_line(H + p)), [])

    def test_the_guest_home_passes_everywhere(self):
        for where in (ZDI,) + ELSEWHERE:
            self.assertEqual(host_data.findings(where, f"cd {H}dev/work/app && ls {H}dev"), [])

    def test_the_user_name_and_a_key_shape_fail_everywhere(self):
        name = "jvc" + "0n"
        key = "sk-" + "ant-api03-" + "A" * 24
        for where in (ZDI,) + ELSEWHERE:
            for text in (name, f"x-api-key: {key}", audit_line(H + "dev/" + name)):
                with self.subTest(where=where, text=text[:20]):
                    self.assertNotEqual(host_data.findings(where, text), [])

    def test_the_repository_passes(self):
        self.assertEqual(host_data.main(), 0)


if __name__ == "__main__":
    unittest.main()
