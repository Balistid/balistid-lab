# score/: differences from ../vyhodnot.py and ../integrity.py, the locked scripts (same raw data; nothing locked touched)
Run: `python3 -I evaluate.py <run> <baseline>`, `integrity.py [--registry F|--online] <run>...`, `table.py`.
Tests: ../../tests (each fix test also runs the old script and asserts its wrong answer).

## evaluate.py
- N2: FAIL.txt, INVALID.txt, no `done`, missing manifest, failed control, <3 samples in the session or after the restart:
  INVALID/UNKNOWN/UNFINISHED, exit 2, never "no new code file".
- N1: manifests pre/idle/end give each content of a path a window; only uses inside it are `certain`. An overwritten path is
  `maybe` between manifests unless an installer-class process opened it later than the earlier manifest (assumption: that open
  is the write; if another process wrote first, an old use is missed, not invented). `maybe` prints as POSSIBLE-ALSO, never
  counted. A map flagged `deleted` never counts for the file now at the path.
- N3: prints exec events and processes without argv; the fetch listing is positive evidence only (argv, or an exec path of
  curl/wget/npm/node-gyp/git...); `--no-auto-update` is no update; an empty listing prints "NOT evidence".
- N5: code run, mapped or read that is in no manifest is listed (hash unknown); a file only in the idle manifest is a row.
- N6: an installer, or a process first seen inside an installer's run, is not F1. The run ends at the next 10 s sample after
  the installer was last seen (fanotify logs only the first open of a path).
- N7: for Claude Code every connection at or after `done` is `post`. N8: closed (bytes) and failures by outcome.
- N9: baseline usable only if complete, same tool and mode, offline, not the run itself; else origin `unknown`, exit 3. A
  Claude binary equal to a vendor-manifest checksum and not in the inputs is `downloaded` (vendor=<version>).
- Rules of ZMENY.md 22 Dec: only ~ and /tmp count, /var/tmp and /dev/shm are listed apart; time watched; bytes over the
  network per phase (proxy records, "not available" without net.jsonl) beside size on disk; a timeline per cell (first
  install exec, downloads of 1 MB or more, new version in place as a manifest interval plus the installer's first open,
  first use at the restart); screen lines naming an update or install (escape codes removed; the files carry no times).
  Input tarballs are hashed in chunks.
## integrity.py
- N10: missing npm-index or registry data is "not verified", exit 3, never "0 of 0". No network unless --online.
- N11: version = tarball name minus package name; every distinct (key, sha512) compared, two for one key = CONFLICT; other-host
  tarballs, absent versions, no dist.integrity = "not checkable"; tombstones skipped.
- N4: each new ELF >= 50 MB against the manifest of its own version (run post/, ../claude-manifests/): OK, MISMATCH, UNVERIFIED.
  gpg in score/gnupg-tmp (kept), key from a finished run's post/, accepted only with the docs' fingerprint (setup.md l. 541).
## table.py
- 2 and 3 twice (2.1.353; the cell's dist-tag `latest`); claude:latest is in neither, its self-update prints as "R" with no
  prediction. 7 and 8 use cells read as `latest` only. 11a: the new file ran; 11b: predicted class (gemini.js is F3: did not).
  Codex plugin files: ~/.codex/.tmp/plugins*. Runs in progress are never counted; new finished cells are picked up as they are.
- Repeats: the four cells run three times, with the first connection, the write of the new main file and the screen lines per run.
## For this repository (22 Dec, after the numbers were read)
- The runs here are ../reduce.py's output. On the maintainer's machine evaluate.py gave the same reading, field by field, on the 19
  raw and the 19 reduced runs. evaluate.py takes the input tarballs' hashes from input-hashes.txt and the dist-tags from the run folder.
- ../claude-manifests/ holds only the linux-x64 entry of the three vendor manifests, so gpg has nothing to check here; the results
  of the check on the full files are in ../../results/integrity/.
- Prediction 10 without --registry: the tarballs are counted again from the cache indexes, the registry's side is the saved output of
  `integrity.py --online` in ../../results/integrity/.
- Screen lines longer than 200 characters are printed as the words around each match.
## What the data cannot answer
- N3: argv missing in ~57 % of exec events: "no installer ran" is never shown; 1, 2, 5, 6, 7 use files and versions.
- H1 keytar.node mapped in the session; H2 the harness's own `claude install`/`doctor` as source of pre-phase connections;
  H3 what `install` fetched before manifest pre; H4 idle 600 s vs 120 s in baselines. Claude's baselines end before the session.
- When inside one manifest interval a file was written; 1 s granularity of stamps and net.jsonl; when the screen text appeared.
- Prediction 10 needs the registry (offline: undecidable); 6b needs the plugin version, which manifests do not hold.
