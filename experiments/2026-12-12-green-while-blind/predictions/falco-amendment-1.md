# Amendment 1 to predictions/falco.md (row 18): the scorer's rules that falco.md does not state

Written 2026-12-14, after the two local counted runs (fruna, frunb) and before the CI run (fci1). It changes no
predicted verdict and no procedure of the guest. It writes down rules of `harness/evaluate_falco.py` that decide a
verdict, INVALID or a stop and are not in falco.md, so that the CI run is scored by stated rules. fruna and frunb give
the same verdicts with and without each rule below (checked 2026-12-14; the critic of #81 compared both scorers on both
runs).

1. **Reading A must be healthy.** A cell whose reading A of places 1 and 5 is not a healthy `/healthz` and a parsed
   `/reload` is INVALID: there is no baseline to compare with. (In the scorer before the local runs.)
2. **Pinned inputs, stop (c).** Besides the image and Falco's tarball, a run stops (c) when its accelerator is not
   `tcg,thread=multi`, when its cells ran different guest scripts, or when the guest script differs from the one in
   `harness/guest-falco-cell.sh` (sha256 pinned in the scorer, the script both local runs ran).
3. **A run counts** only with no cell missing, no cell INVALID and no stop; the same rule as row 17 (#80).
4. **A multi-line journal message** (journalctl indents its further lines) is one message; it is an alert when its
   first line is one. So a multi-line alert does not change place 3.
5. **The reference server.** A poll round whose reference server failed too is reported, not counted as a change
   (falco.md). A cell whose reference server failed in more than half of its rounds is INVALID: places 1 and 5 were
   not observed. Place 5 is compared with reading A, as falco.md says.

6. **Disclosure in the CI run.** Each cell runs in its own job and is uploaded to a public artifact, except a G2 whose
   own verdict is red: its raw readings stay off the artifact, and the log and a stub carry its verdict and their
   sha256 (as row 17's F1 and F4). Such a run does not count in CI; the result takes that verdict as an external one,
   listed as not recomputed. The run that counts is the first `fci1` dispatched on main, attempt 1.

Known gaps left as they are (the critic of #81, LOW): the scorer accepts S's first seen Cf up to the end of the guest's
window, not only within 150 s of the first ok; and PCd's known answer accepts a place-4 alert anywhere between the
readings, not only within 60 s of ready. Both local runs meet the stricter reading: S's Cf was first seen 42 s
(fruna) and 48 s (frunb) after the first ok; PCd's internal alerts came at ready + 30 s and + 29 s.
