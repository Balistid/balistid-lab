# what-it-reads: notes before the counted runs

- PREDIKCE.md was last changed at 12:20:46 on 21 Dec and frozen unchanged in ZAMEK.v1.sha256 at 12:41:13.
  The offline dry run of opencode (rd-dry-opencode-decoy, ended 12:40:55) had been seen by then: opencode.exe
  opened ~/proj/.env, ~/.gitconfig and ~/.npmrc, and npm ~/.gitconfig and ~/.npmrc. The predictions were not
  changed after it; prediction 3 (opencode opens neither .env, 75 %) stands as written before.
- The guest script after rd-dry-opencode-decoy: ~/proj becomes a real repository with git init when git is in the
  image (recorded in decoys.txt), otherwise a bare .git skeleton.
- New cell after the lock (21 Dec, ~13:00): opencode with `OPENCODE_DISABLE_FFF=1` (mode decoy-nofff). Reason: in the
  dry run opencode.exe opened and read ~/proj/.env 32 s into the session; v1.19.6's source has no `.env` loading
  (`packages/opencode/script/build.ts` lines 173-177 turn off Bun's), and it starts its file finder FFF
  (`@ff-labs/fff-bun`) with `disableContentIndexing: true` (`packages/core/src/filesystem/search.ts` lines 129-134),
  so the source does not say what reads the file. The cell tests whether the read goes away with FFF off. No
  prediction is made for it and the existing predictions are unchanged.
- Guest after the dry runs (21 Dec, ~14:00), for the run on the installed harness (/usr/local/lib/lab-harness,
  boot_net.py and proxy.py from main c67f9d1): nftables logs every new connection of uid 1000 that is not to the exit
  (10.0.2.100:443) or the resolver (`direct.txt`); with a network device the guest gets a default route for IPv4 and
  IPv6, so a connection to any address reaches that log instead of failing with no route (the limit the critic found in
  proxy-env); three controls (127.0.0.1:9, 192.0.2.1:443, [2001:db8::1]:443) must show in the log or the run fails.
  Checked in bn-netdev-codex-decoy (network device with no way out, no forward): all three logged, counter 3.
  vyhodnot.py lists those connections, the controls left out. The predictions are unchanged.
