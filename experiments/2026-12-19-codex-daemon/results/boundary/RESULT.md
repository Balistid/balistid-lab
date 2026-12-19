# Boundary check, result (19 Dec 2026)

Prediction: PREDIKCE.md (sha256 05ac82f8…, frozen in ZAMEK.sha256 before the runs; `sha256sum -c` passed at the start
of beh.sh). Two boots, no network device, row 17's boot.py from main, QEMU TCG, one 180 s session without a login each.

| version | daemon (`app-server --listen`) and control socket | first seen | gcp / gateway wizard default (`codex features list`) | `daemon stop` | prediction |
|---|---|---|---|---|---|
| 0.173.0 (run cdw-hranice-01730) | yes, both | 40 s after the session started (10-second process samples), while the TUI showed the sign-in screen | false / false | — | as predicted |
| 0.174.0 (run cdw-hranice-01740) | no, neither, in the session and the 5 minutes after | — | true / true | `notRunning`, `managedCodexVersion: null` | as predicted |

Both runs count: the TUI process was seen in each session (17 samples in 0.174.0), `codex --version` matched, and the
session ended on the sign-in screen in both. Without a network nothing stopped 0.173.0 before the daemon step, so the
difference is not the network. Codex's own log in 0.174.0 shows the embedded app server at work
(`codex_app_server::message_processor`) and no line about the daemon; it does not name the reason, the source does.

So, seen at run time: with default settings a signed-out user gets the daemon by itself in 0.173.0 and not in 0.174.0,
which is where the setup wizards turn on by default (`bisect_source.py`). n = 1 per version, offline.
