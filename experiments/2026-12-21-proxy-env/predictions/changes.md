# proxy-env: notes before the counted runs

- PREDIKCE.md was written at about 10:20 on 21 Dec, before the first dry run finished, and is frozen unchanged in
  ZAMEK.sha256 after the offline dry runs: prx-dry-gemini-proxy and prx-dry-codex-proxy (18 samples each; every
  request of either tool went through the guest proxy, offline), and prx-dry2-codex-proxy, the first with the positive
  control (a direct connection of uid 1000 to 127.0.0.1:9 before the session), which the nftables log caught.
- Offline, a direct connection to the exit has no route, so no packet and no log line: the dry runs check the
  mechanism, not the result.
