# Runs of the wall table v2 that are not counted (ENGINEERING.md V5)

These runs were made and are kept here so that none is hidden. No number in the repository rests on them, and
`tools/recompute.py` does not read this directory, because it holds no result JSON. The counted runs of table v2
are v3locc, v3locd and ci1 of run 46858909500, in [../2026-12-02-table-v2-sandbox-walls.json](../2026-12-02-table-v2-sandbox-walls.json).

| run | image (sha256) | when (serial log's file time, Prague) | what is kept | why it is not counted |
|---|---|---|---|---|
| v2loca | 2c06b7a8... | 2026-12-01 21:47 | `out/` (exported observations), serial log, image, VM and QEMU records | made before rows were isolated (every row now starts from a fresh home) |
| v2locb | 2c06b7a8... | 2026-12-01 21:55 | the same | the same |
| ci1-run46733354565 | 2c06b7a8... | CI run 46733354565, created 2026-12-01 20:03 UTC (workflow_dispatch on main, 4d2e28c) | `out/`, serial log, image and VM records, downloaded from the run's artifact `table-ci1` on 2026-12-03 | the same; also, Claude Code aborted on P3c and P6c under QEMU TCG on the CI runner (sandbox-walls README) |
| v3loca | eb04fdf5... | 2026-12-02 12:30 | serial log, image and VM records (the output disk is empty) | interrupted when the machine was suspended: 210 `ZDI\| done` lines (one per row finished), no end line |
| v3locb | eb04fdf5... | 2026-12-02 12:30 | the same | the same |

Every run booted the snapshot's kernel a9276f97... (`image.txt`). The local runs come from the M5 worktree's
harness directory, copied unchanged. The CI run's files come from its artifact, copied unchanged. The images
themselves are not in the repository. The `ANTHROPIC_API_KEY=sk-ant-dummy-not-a-key` in some launch lines and
stderr files is the harness's own placeholder for the fake model API (`harness/guest/launch.sh`), not a key.
