#!/usr/bin/env python3
# Existing tool: git bisect (https://git-scm.com/docs/git-bisect): it needs a clone and a test to run; this only reads three files per release tag through GitHub's API.
"""In which Codex CLI release does a signed-out user stop getting the daemon by default? Reads, for every stable tag
rust-v0.157.0 to rust-v0.179.0, codex-rs/tui/src/startup_orchestration.rs (does the daemon's auto-start skip when the
GCP setup wizard is possible and there is no auth?) and codex-rs/features/src/lib.rs (are the GCP and gateway wizards
on by default?), plus the release date. Reads source only; runs nothing from Codex.

  python3 -I bisect_source.py        (uses `gh api`; GH=<other gh-compatible command> to change it)"""
import json
import os
import re
import subprocess

GH = os.environ.get("GH", "gh")


def api(path, raw=False):
    cmd = [GH, "api", path] + (["-H", "Accept: application/vnd.github.raw"] if raw else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def default(src, feature):
    m = re.search(r"id:\s*Feature::" + feature + r",\s*key:[^}]*?default_enabled:\s*(\w+)", src or "", re.S)
    return m.group(1) if m else "absent"


print("| release | published | auto-start skipped for the GCP wizard without auth | gcp_setup_wizard default | gateway_setup_wizard default |")
print("|---|---|---|---|---|")
for n in range(157, 180):
    tag = f"rust-v0.{n}.0"
    rel = api(f"repos/openai/codex/releases/tags/{tag}")
    if not rel:
        continue
    start = api(f"repos/openai/codex/contents/codex-rs/tui/src/startup_orchestration.rs?ref={tag}", raw=True) or ""
    feats = api(f"repos/openai/codex/contents/codex-rs/features/src/lib.rs?ref={tag}", raw=True) or ""
    skip = "Feature::GcpSetupWizard" in start and "daemon_exclusion" in start and "load_auth" in start
    print(f"| 0.{n}.0 | {json.loads(rel)['published_at'][:10]} | {'yes' if skip else 'no'} | "
          f"{default(feats, 'GcpSetupWizard')} | {default(feats, 'GatewaySetupWizard')} |")
