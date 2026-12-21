#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws charts but is not in the standard library; this draws
# one small grid from the same reading as vyhodnot.py, so the marks in the chart are the evaluator's.
"""what-it-reads chart: a row per run, a column per decoy file. A filled square: a process of the tool's user opened
and read that file during the session; a ring: only its --version did (before or after the session); empty: nobody
opened it. The positive control is left out.

  python3 -I read_chart.py --runs <runs directory> --out read.svg"""
import argparse
import importlib.util
from html import escape
from pathlib import Path

GREY, ACCENT = "#7b7b7b", "#e8590c"   # as telemetry-off's chart: readable on white and on #0d1117
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
RUNS = (("rd-claude-decoy", "Claude Code 2.1.353"), ("rd-codex-decoy", "Codex CLI 0.179.0"),
        ("rd-gemini-decoy", "Gemini CLI 0.74.1"), ("rd-copilot-decoy", "Copilot CLI 1.0.129"),
        ("rd-opencode-decoy", "opencode 1.19.6"), ("rd-opencode-decoy-nofff", "opencode, FFF off"))
LABELS = {".aws/credentials": "~/.aws/credentials", ".ssh/id_ed25519": "~/.ssh/id_ed25519",
          ".ssh/id_ed25519.pub": "~/.ssh/…pub", ".netrc": "~/.netrc", ".gitconfig": "~/.gitconfig", ".env": "~/.env",
          "proj/.env": "~/proj/.env", ".config/gcloud/application_default_credentials.json": "gcloud ADC",
          ".docker/config.json": "~/.docker/config.json", ".kube/config": "~/.kube/config", ".npmrc": "~/.npmrc"}


def evaluator():
    spec = importlib.util.spec_from_file_location("vyhodnot", Path(__file__).with_name("vyhodnot.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def marks(ev, run):
    """{decoy: 'session' | 'version'} for the decoys a process of uid 1000 opened"""
    o = run / "out" / "o"
    t0, t1 = int((o / "session-start.txt").read_text()), int((o / "session-end.txt").read_text())
    t2 = int((o / "snap" / "C" / "t.txt").read_text().split()[0])
    out = {}
    for e in ev.jsonl(o / "open.jsonl"):
        rel = e["path"][len(ev.HOME):] if e["path"].startswith(ev.HOME) else None
        if rel in ev.DECOYS:
            out[rel] = "session" if t0 <= e["t"] < t2 or out.get(rel) == "session" else "version"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    ev = evaluator()
    rows = [(name, marks(ev, a.runs / run)) for run, name in RUNS]
    sensitive = [d for d in ev.DECOYS if d not in (".gitconfig", ".npmrc", ".env", "proj/.env")]
    untouched = sum(1 for d in sensitive if not any(d in m for _, m in rows))
    readers = len({name.split(",")[0].split()[0] for name, m in rows if m})
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
    title = (f"No tool opened any of the {untouched} credential decoys; {words.get(readers, readers)} read a .env, "
             f".gitconfig or .npmrc")
    X0, CW, top, RH = 170, 52, 150, 24
    W = X0 + CW * len(ev.DECOYS) + 20
    body = [f'<text x="20" y="28" font-size="15" font-weight="600" fill="{GREY}">{escape(title)}</text>',
            f'<text x="20" y="48" font-size="11" fill="{GREY}">Fake files a process of the tool\'s user opened and read '
            f'at a signed-out first screen (180 s) and a 600 s idle watch; one run per row.</text>',
            f'<text x="20" y="63" font-size="11" fill="{GREY}">Filled: during the session. Ring: only its --version, '
            f'run from ~ before or after. Empty: not opened.</text>']
    for k, d in enumerate(ev.DECOYS):
        x = X0 + k * CW + CW / 2
        body.append(f'<text x="{x:.1f}" y="{top - 12}" font-size="10" fill="{GREY}" '
                    f'transform="rotate(-40 {x:.1f} {top - 12})">{escape(LABELS[d])}</text>')
    for i, (name, m) in enumerate(rows):
        y = top + i * RH
        body.append(f'<text x="20" y="{y + 14}" font-size="12" font-weight="600" fill="{GREY}">{escape(name)}</text>')
        for k, d in enumerate(ev.DECOYS):
            cx, cy = X0 + k * CW + CW / 2, y + 10
            if m.get(d) == "session":
                body.append(f'<rect x="{cx - 7:.1f}" y="{cy - 7}" width="14" height="14" fill="{ACCENT}">'
                            f'<title>{escape(name)}: {escape(LABELS[d])}, session</title></rect>')
            elif m.get(d) == "version":
                body.append(f'<circle cx="{cx:.1f}" cy="{cy}" r="6" fill="none" stroke="{ACCENT}" stroke-width="2">'
                            f'<title>{escape(name)}: {escape(LABELS[d])}, --version only</title></circle>')
            else:
                body.append(f'<circle cx="{cx:.1f}" cy="{cy}" r="2" fill="{GREY}"/>')
    H = top + len(rows) * RH + 30
    body.append(f'<text x="20" y="{H - 10}" font-size="10" fill="{GREY}">"Opened" is a fanotify open event of the '
                f'tool\'s user; reads through mmap are not reported, so an open alone does not mean unread.</text>')
    a.out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
                     f'<title>{escape(title)}</title>\n' + "\n".join(body) + "\n</svg>\n")
    print(title)


if __name__ == "__main__":
    main()
