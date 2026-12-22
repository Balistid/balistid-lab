# autofetch: notes and changes after the prediction was frozen

- PREDIKCE.md frozen unchanged in ZAMEK.v1.sha256 at 18:13:01 CET on 21 Dec, before any run of this experiment (dry
  or counted). Seen before it: the logs of rows 24-27 (exploratory, root-owned prefix, all `latest`), listed in its
  "already seen" paragraph.
- Leader's go (21 Dec): N-1 cells, user-owned npm prefix, restart phase, exec logged everywhere. Claude Code: the
  native layout the docs recommend, "if otherwise the self-update does not start". Because the docs say npm installs
  auto-update too when the prefix is writable (setup.md l. 196, 483) and which path wins cannot be known offline,
  Claude Code `previous` runs in both layouts (11 runs, not 10).
- While preparing the native layout the lane opened the first 60 lines of the npm wrapper's `install.cjs`. That was
  against the lab's rule for Claude Code (docs, behaviour in runs and metadata only; leader, 21 Dec). Nothing from it
  is used or quoted; the native layout rests on the docs (setup.md l. 212, 231, 491) and `claude doctor`'s output.
- guest-fetch.sh after the first dry run was started (af-dry-gemini-previous, 18:15): copies npm's cache index
  (`npm-index`) at the end, for integrity.py. Collecting only; no measured behaviour depends on it.
- First dry run's restart session wrote the marker `restart-start` a second time; the session is now named `rerun`
  (guest-fetch.sh, beh-dry.sh), and vyhodnot.py keeps the first marker. Its exec filter left out the harness's own
  shells. Found on af-dry-gemini-previous, 18:40.
- af-dry-claude-previous-native (18:53): the native layout is recognised (`claude doctor`: "Auto-updates: enabled",
  channel latest) but warns "Running native installation but config install method is 'not set'. Fix: Run claude
  install". The installer script ends with that step, so the guest now runs `versions/<v> install <v>` after the
  layout (native-install.txt); checked offline in af-dry2-claude-previous-native. Offline, Claude Code shows "Unable
  to connect to Anthropic services" and exits, so its dry runs stop at the session check, as in what-it-reads.
- af-dry-codex-previous (19:47): Codex ran (its "Sign in with ChatGPT" screen is in session.txt) but the session
  check failed: the sampler cut each argument at 120 characters, and under `~/.npm-global` the vendored binary's path
  is longer, so the `SEEN` pattern never saw `bin/cod`. The cut is now 400 characters; codex:previous is dry-run again
  (af-dry2). The pattern itself is unchanged.
- 21 Dec ~19:40: the installed harness changed to f91d15e (boot_net.py 35790b38…, proxy.py 175f1844…; the old one is
  kept as lab-harness.old-20261221193956). Dry runs af-dry-gemini-previous … af-dry-claude-latest ran on the old one
  (boot_net.py 0e5ad9cc…); they stay valid as the offline baseline (leader). beh-dry.sh and beh-net.sh pin the new
  sums. The new boot_net.py keeps the options used here and the provenance lines beh-net.sh checks.
- Locks (leader, ~20:00): lock 2 belongs to the agent-touch batch, 0 to Codex; this lane uses heavy lock 1 only,
  through `flock -E 200 -w 500` around the boot (no GWB_LOCK), code 200 = wait and retry. At 20:21 the leader paused
  the dry loop with a STOP file and removed it later; the remaining dry runs restarted at ~20:30 on lock 1.
  beh-dry2.sh is superseded by `PFX=af-dry2 bash beh-dry.sh` and not used; it now exits at once (it still named lock 2).
- Dry runs on the guest that is locked (73996f67…, from 20:25 on lock 1): codex, copilot, opencode and gemini
  `latest` and af-dry2-codex-previous passed (controls read/exec/maps 1/1/1, the tool in 18 samples of the session
  and 12 of the rerun). Claude Code cannot start offline, so its dry runs stop at the session check; in
  af-dry2-claude-previous-native the installer step worked offline ("Claude Code successfully installed! Version:
  2.1.352", launcher symlink into versions/) and `claude doctor` then read "Config install method: native",
  "Auto-updates: enabled", "No installation issues found". The Claude Code offline baselines therefore end before
  the session; its "downloaded" class rests on the input tarballs and the pre-session manifest.
- Baselines for vyhodnot.py, per cell: af-dry-<cell>, except codex:previous → af-dry2-codex-previous and
  claude:previous-native → af-dry2-claude-previous-native.
- Limits for the README: (1) the tool is installed into `~/.npm-global` (prefix in `~/.npmrc`), not the root-owned
  `/usr/local` of rows 24-27, so npm-based self-updates can succeed as on an nvm install; paths under `~` therefore
  include the tool's own files. (2) Claude Code's native layout is built from the npm platform package's binary (the
  docs: "the same native binary as the standalone installer", setup.md l. 491), not by the installer script, which
  needs the network. (3) The vendor manifest check of Claude Code runs in the guest after every phase (post), through
  the same proxy; those connections are counted apart.
- 21 Dec 22:36 (installed and checked on disk), after #108 (main 5e796ce): the
  installed harness becomes boot_net.py dff73c3b… (proxy.py unchanged, 175f1844…). Against the previous install
  (35790b38…) every changed line is in `FAT_UNPACK` and `fat_archive` (commits fe34030 and 5e796ce), which run only
  with GWB_FAT_OUTPUT; this experiment never sets it, so no smoke boot. beh-net.sh pins the new sum (only line 21
  changes) and ZAMEK.sha256 is renewed; PREDIKCE.md (df969090…), guest-fetch.sh (73996f67…), VSTUPY.sha256 and
  vyhodnot.py are unchanged. beh-dry.sh pins it too.
- The previous full lock (beh-net.sh 4f1b3cca…, harness 35790b38…) is kept as ZAMEK.v2-harness35790b38.sha256; the new ZAMEK.sha256 was written at 22:37:19 CET.
- 21 Dec 23:23 CET, after a review of the scripts (red-team-20261221/d/NALEZY.md), while af-claude-previous-native was
  still running and before anyone in this lane had seen a result of a Claude Code cell (af-gemini-previous had ended
  and was read by the reviewer). The run goes on unchanged; nothing locked was edited.
  (1) npm `latest` of Claude Code is 2.1.354 (af-claude-previous-native.dist-tags.json), the predictions name 2.1.353.
  They are not changed. Predictions 2 and 3 are reported twice: word for word (2.1.353), and as "the version `latest`
  pointed to in that cell's dist-tags"; the README says which is which. claude:latest (2.1.353) is read as a
  `previous` run, as PREDIKCE.md already says.
  (2) The guest saves the signed manifests of 2.1.352 and 2.1.353 only. That of 2.1.354 was fetched on the host into
  manifests-354/ and its signature is still to be checked with the vendor's key.
  (3) vyhodnot.py and integrity.py are not used for published numbers as they are: findings N1, N2 and N5 to N11 are
  fixed in new files beside them, on the same raw data. N3 cannot be repaired: argv is often empty, so "no installer
  process was seen" is not evidence that none ran, and predictions 1, 2 and 5 to 7 rest on files and versions instead.
- 22 Dec 00:13 CET, rules for the evaluator in score/ (leader). Seen when this was written: the results of
  gemini:previous, copilot:previous and claude:previous-native. Not seen: the other eight cells (claude:previous was running).
  (1) Prediction 11 is reported in two parts: "the new file ran" and "in the predicted class". For Gemini the class was F3 and
  F1, the prediction said F1; the README says so and does not call the second part fulfilled.
  (2) When a file was overwritten in place, a use counts only when it is certain; possible uses are printed as possible.
  (3) claude:latest does not enter predictions 2 and 3, which name the `previous` cells. If it updates itself to 2.1.354, that
  is reported as a result without a prediction.
  (4) The offline baselines of Claude Code end before the session, so the origin of a new file there is "unknown" unless its
  sha256 is in the vendor's manifest. No new baseline is run for it.
  (5) A new code file is one under ~ or /tmp, as PREDIKCE.md says. Files under /var/tmp and /dev/shm are listed apart.
  (6) Codex's "plugin files" are the paths of the plugin sync seen in the exploratory rows 24 and 27, not a new guess.
  (7) Sizes are files on disk after unpacking, not bytes over the network; the README gives both when it gives one.
  (8) "Did not update" for Claude Code's native layout means: not within one run of about 16 minutes, with 2.1.354 published
  the same day. The cause is not known and is not guessed.
- 22 Dec 01:58 CET, repeats (leader), written before any of them ran. Seen: the results of the previous cells of Gemini,
  Copilot and Claude Code (both layouts). beh-rep.sh runs copilot:previous, gemini:previous, claude:previous-native and
  claude:previous twice more (af-r2-*, af-r3-*) after af-net has ended, with the same pinned harness, guest script, inputs and
  idle time. They are repeats, not new predictions: every one is reported, whatever it shows, as "k of 3 runs". The prediction
  table is marked from the first run only. A repeat counts only if the dist-tag `latest` of the tool is the one of the first run;
  otherwise it is listed apart with its versions.
- 22 Dec 02:05 CET, Copilot, first run, wording for the README (leader). The proxy's connection to release-assets stayed open until
  the session was ended (177.8 s), so its length is not the time of the download. Files of the new package were unpacked from
  27.6 s after the session start (open.jsonl), and the screen was recorded to 180 s: no text about an update is in session.txt.
  Say "nothing about it appeared on the screen in the 180 s we recorded, without a login or input", not "silent": the vendor says
  a message goes into the timeline (copilot-cli #1092), and Copilot has a log in ~/.copilot/logs whose content we did not keep.
  Size: 380 MB received on that connection; it may hold two downloads (package and binary). Prior reports: #3328 (nothing shown,
  no size), several sizes on disk. The changelog says auto-update is off in CI by default (1.0.107): no claim about CI.
  Settled from open.jsonl of the same run: there were two archives. github-copilot-1.0.129-linux-x64.tgz was read at 27.6 s and
  unpacked into ~/.cache/copilot/pkg/linux-x64/1.0.129 by 30.3 s; copilot-linux-x64.tar.gz was opened at 30.6 s, read at 41.0 s,
  and its `copilot` binary written into ~/.npm-global. So the update was in place by about 42 s and the recorded screen
  went on to 180 s without a word about it.
