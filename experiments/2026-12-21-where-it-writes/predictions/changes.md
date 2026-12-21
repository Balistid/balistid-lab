# where-it-writes: notes before the counted runs

- PREDIKCE.md was written at about 22:00 on 20 Dec, before any dry run of this measurement had finished, and is
  frozen unchanged at 23:31 in ZAMEK.sha256, after the six offline dry runs (codex-var, gemini-var, opencode-xdg,
  copilot-var, codex-xdg, copilot-xdg: each 18-19 samples, no FAIL; Claude Code cannot start offline).
- Three dry runs of the first attempt were stopped at 22:13 for memory (three VMs at once filled the swap); kept as
  xdg-dry-*-preruseno, not used. The second attempt ran two VMs at a time.
- The counted runs start from beh-net.sh 5de3521f… (xdg-net unit, started by the operator at about 22:55), which pins
  boot-xdg.py, proxy.py, guest-xdg.sh and VSTUPY.sha256 and checks each run's provenance.

- 21 Dec ~01:00, vyhodnot.py (method fix, no counted result had been read with the old version except the four runs
  of 20 Dec, whose file lists do not change): it now also groups pre.txt, the listing taken just before the marker,
  because Copilot's `--version` unpacks its ~400 MB runtime into ~/.cache before the session, which the marker hid.
  ZAMEK.sha256 v1 (PREDIKCE.md unchanged) is kept as ZAMEK.v1.sha256; v2 adds the new vyhodnot.py and this note.
