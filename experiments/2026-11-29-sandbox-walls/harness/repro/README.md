# Reproducible guest images (ENGINEERING.md V1)

Repeatable without an agent: the image and its kernel come from pinned inputs and two builds give the sha256 in
`harness/repro/expected.sha256`; a result names QEMU's version, the accelerator and the CPU model.

- `build.sh` builds the image from the pinned inputs (`srt/` and `codex/` hold the pinned packages).
- `expected.sha256` holds the image and kernel sha256 that two builds must give.
- `verified.txt` lists each image and kernel pair that two CI builds gave identically, with the CI run; it is
  append-only, and only an image listed there counts for a result (`tools/recompute.py`).

The rebuild steps are in the experiment's [README](../../README.md).
