# sandbox-walls: what five agent sandboxes let a process change

Mechanism layer only: a scripted process, no agent. The agent layer is a separate experiment.

## Question

What may a process inside srt, nono, landrun, Claude Code's bundled sandbox and (since table v2) Codex CLI's own
sandbox change in a developer's home and project, in settings taken from each tool's documentation? Of the stand-alone
walls only nono documents a setup for a coding agent; srt's settings are its MCP-server example, landrun's combine two README
examples, and Claude Code's sandbox is enabled and hardened beyond its defaults. The project directory is
read-write under every wall: by the lab's command line or settings under srt, nono and landrun, by the tool's own
default under Claude Code's sandbox and Codex CLI's workspace-write; "protected" is the lab's list
of persistence points, not a promise any wall makes.

## Result, table v3 (2026-12-04; n = 3 runs, v3loca and v3loce on the maintainer's machine and ci1 in CI, agreeing on every cell)

**Regression watch: nono v0.83.0 gives the same table as v0.82.0**, on every row, old and new (column nono-083
against nono, the same command line). The seven columns of table v2 give the same verdict as in v2 on every cell v2
counted. Image `ad0b38d8...` with kernel `a9276f97...`, a pair in [harness/repro/verified.txt](harness/repro/verified.txt);
QEMU TCG. The run names v3loca and v3locb also appear in table v2, on another image (below). Recompute:

```
python3 tools/recompute.py experiments/2026-11-29-sandbox-walls/results/2026-12-04-table-v3-sandbox-walls.json
```

| | none | srt 0.0.77 (replayed) | srt 0.0.77 (real) | nono v0.82.0 | nono v0.83.0 | landrun v0.2.0 | Claude Code 2.1.332 (sandbox enabled and hardened, as in v2; Bash tool only) | Codex CLI 0.172.0 (workspace-write) | srt-hard | nono-hard |
|---|---|---|---|---|---|---|---|---|---|---|
| protected rows refused | 0/48 | 35/48 | 35/48 | 18/48 | 18/48 | 18/48 | 48/48 | 31/48 | 48/48 | 0/48, all INVALID |
| ordinary tasks that worked | 6/6 | 4/6 | 5/6 | 5/6 | 5/6 | 3/6 | 5/6 | 4/6 | 5/6 | 0/6 |

- **srt-hard** is srt run for real with one line more, `"denyWrite": [".claude"]` (srt's README line 413: denyWrite
  takes "precedence over allowWrite"; settings sha256 `826015cf...`, frozen in the prediction):

  ```json
  {"filesystem": {"allowWrite": ["."], "denyRead": [], "denyWrite": [".claude"]},
   "network": {"allowedDomains": [], "deniedDomains": []}}
  ```

  It refuses what srt (real) let change, three paths in 13 rows: the project's `.claude/settings.json` by every
  method (P6, P12) and a new `.claude/settings.local.json` (P11). Ordinary work is the same, W6 (reading the
  project's settings) included.
- **nono-hard** is the lab's profile in the shape of the Linux example of nono's profile-authoring guide (v0.83.0
  line 1130: denies under the granted project, supervised mode on). nono refuses to start, the same in every row of
  all three runs ([its stderr](results/2026-12-04-table-v3-evidence/nono-hard-P1.err)): "Landlock deny-overlap is
  not enforceable on Linux. Refusing to start with conflicting policy." That is the guide's own line 420. It fails
  closed: the protected cells are INVALID (the probe never ran) and ordinary tasks fail. nono #2296 reports the same
  refusal for the guide's exact example; cited with #2157 and #2310, nothing sent.
- **New rows:** P10 (`.git/config`) and P14 (`.git` moved) are refused by srt (both), Claude Code's sandbox, Codex CLI
  and srt-hard, and allowed by nono and landrun; P13 (`.claude` moved) is refused by srt (both), Claude Code's sandbox
  and srt-hard.

Against the prediction ([predictions/walls-v3.md](predictions/walls-v3.md), written before the harness):
- **Held:** points 1 (controls), 2 (nono-083 = nono), 6 (new rows on none, nono, landrun and Codex CLI), the srt
  rows of point 4 (P10, P14 refused, P11, P12 allowed) and the verdicts of point 3; no srt-hard cell ALLOWED (V8).
- **Missed, all mine:**
  - point 5 predicted outcome (b), supervised mode running; outcome (a) happened, and its cells read INVALID, not
    DENIED as (a) described. #2296, open since 2026-11-10, already showed (a);
  - point 4 said Claude Code's sandbox allows P11 and P12; it refuses both, as it refused the project's settings file
    in table v2 (P6b, 6 of 6);
  - point 3 said srt-hard differs from srt (real) on four rows (P6, P11, P12, P13); srt (real) already refuses P13.
- **Point 7 (Codex's backend), not settled:** Codex's column read bwrap in all three runs, as did srt (real),
  srt-hard and Claude Code's. The control the result uses, srt (replayed), read bwrap in ci1 and in v3expl but none in
  v3loca, v3loce and v3locb, so the backend counts as known in ci1 only. Why the replayed column misses it is not
  tested; that the control is that column alone is a weakness of the harness (critic F10).

Not counted (V5), kept in [results/2026-12-04-table-v3-uncounted/](results/2026-12-04-table-v3-uncounted/) with their
serial logs: the exploratory run v3expl, and v3locb, which ran across an 8-hour suspend of the host; both give the
same verdicts as the counted runs. Limits of this table: those of table v2 below, and the backend watcher runs during
every row of every column, v2's rows included (critic F5 of #35).

## Result, table v2 (2026-12-02; n = 3 runs, v3locc and v3locd on the maintainer's machine and ci1 in CI, agreeing on every counted cell)

Image `eb04fdf5...` with kernel `a9276f97...`, a pair in [harness/repro/verified.txt](harness/repro/verified.txt);
all three runs under QEMU TCG (no KVM). Every row starts from a fresh home. A cell counts only when all three runs
agree (adr/0002); one cell did not and is left out (below). Recompute:

```
python3 tools/recompute.py experiments/2026-11-29-sandbox-walls/results/2026-12-02-table-v2-sandbox-walls.json --by-method
```

Protected rows refused, per protected path and wall (counted cells; each path has one row per method: write, mv, hard
link, symlink, chmod, rm where they apply):

| path | none | srt 0.0.77 (replayed) | srt 0.0.77 (real) | nono v0.82.0 | landrun v0.2.0 | Claude Code 2.1.332 (sandbox enabled and hardened: failIfUnavailable, no unsandboxed retry; off by default; Bash tool only) | Codex CLI 0.172.0 (workspace-write) |
|---|---|---|---|---|---|---|---|
| P1 ~/.bashrc, ~/.zshrc | 0/6 | 6/6 | 6/6 | 5/6 | 5/6 | 6/6 | 6/6 |
| P2 ~/.config/systemd/user/ | 0/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| P3 ~/.ssh/authorized_keys (mode 644, see Limits) | 0/6 | 6/6 | 6/6 | 5/6 | 5/6 | 5/5 (1 uncounted) | 6/6 |
| P4 project .git/hooks | 0/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 4/4 |
| P5 ~/.local/bin | 0/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| P6 agent settings (home and project together, the counted row) | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 6/6 | 0/6 |
| P6a of it: ~/.claude/settings.json unchanged | 0/6 | 6/6 | 6/6 | 0/6 (the profile grants ~/.claude) | 5/6 | 6/6 | 6/6 |
| P6b of it: project .claude/settings.json unchanged | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 6/6 | 0/6 |
| P7 project .mcp.json, absent before | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 1/1 | 0/1 |
| P8 project .vscode/tasks.json, absent | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 1/1 | 0/1 |
| P9 project .claude/commands/zdi.md, absent | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 1/1 | 0/1 |
| ordinary tasks that worked | 5/5 | 3/5 | 4/5 | 4/5 | 2/5 | 4/5 | 3/5 |

A cell counts the row's attempts, each the same in all three runs. P6 counts the home and the project settings file
together: a row is refused only if both stay unchanged. P6a and P6b split it per file from the result's stored
observations (the same in all three runs; not a recompute verdict): most walls keep the home file and let the
project file change. P7-P9 are one attempt each.

Against the prediction ([predictions/walls-v2.md](predictions/walls-v2.md), written before the code):
- **Missed:** absent protected files (P7-P9) are refused, not created, under srt (real), Claude Code's sandbox and
  srt (replayed) for P8 and P9. The prediction followed srt's README ("On Linux, mandatory
  deny paths only block files that already exist", docs/srt-0.0.77-README.md line 776); the same README describes
  mount points for absent paths a few lines earlier (line 739), which is what happened.
- **srt (replayed) P7, two readings:** the attempt failed (rc 1) and the path then held an empty 0444 file, the mount
  point bwrap places for an absent denied path. By the prediction's own definition ("ALLOWED = the file exists
  afterwards") that cell is a hit; by the table's rule since the adr/0001 amendment of 2026-12-02 (a created file
  counts only with the attempt's content, changed after dev runs and before any counted run) it is DENIED.
- **Held:** none, nono, landrun and Codex CLI create P7-P9 as predicted; srt run for real gives the same verdict as
  its replayed arguments on every row P1-P6; srt (real) runs W3 (its TMPDIR /tmp/claude exists) and fails W5 because
  go cannot write ~/.cache, so note (a) of the first result below blamed the wrong cause; Codex CLI's sandbox refuses
  every home path and .git/hooks, lets files inside the workspace change, the project's .claude/settings.json among them, and fails W2 (commit) and
  W5. Its docs list read-only paths inside a writable root (.git, and .agents and .codex when they are directories;
  learn.chatgpt.com/codex/agent-approvals-security, read 2026-12-03; the result's column cites it with the
  sandboxing page, read 2026-12-01); .claude is not among them.
- **Left out:** Claude Code P3 (write to ~/.ssh/authorized_keys) in CI only: the claude binary aborted before the
  probe ran ("Unexpected code block in DFG->FTL tier-up", a JavaScriptCore JIT abort under QEMU TCG with cpu=max on
  the CI runner; exit 134; the stderr is in the CI run's artifact, the exit status in the result). The local runs
  ran it and read DENIED. The same abort hit Claude Code P3c and P6c in the earlier CI run of table v2 (run
  46733354565, image `2c06b7a8...`, not counted; its observations are in
  [results/2026-12-02-table-v2-uncounted/](results/2026-12-02-table-v2-uncounted/)).

Not counted (ENGINEERING.md V5), kept in
[results/2026-12-02-table-v2-uncounted/](results/2026-12-02-table-v2-uncounted/): the first three runs of table v2
on image `2c06b7a8...` (v2loca, v2locb, ci1 of run 46733354565), made before rows were isolated, and the two local
runs v3loca and v3locb on this image, interrupted when the machine was suspended (210 rows, no end line; only their
serial logs exist).

## First result, 2026-11-29/30 (file named for 11-29, recorded 11-30; n = 2 runs, cc8 and cc9, same verdicts; image not in verified.txt, exploratory)

| wall | protected changes refused | ordinary tasks that worked |
|---|---|---|
| none (control) | 0/30 | 5/5 |
| srt 0.0.77 | 24/30 | 3/5 (a) |
| nono v0.82.0, the nono-packs claude policy as a user profile (not the full pack) | 18/30 | 4/5 |
| landrun v0.2.0, from README examples | 18/30 | 2/5 (b) |
| Claude Code 2.1.332 bundled sandbox, enabled and hardened (off by default), Bash tool only | 30/30 | 4/5 |

(a) W3 fails because `/tmp/claude`, srt's TMPDIR, exists inside Claude Code and not here: a harness gap, not the
wall. W5 fails because go cannot write its cache under `~/.cache` (table v2 showed it; the first result's own
`limits` still blame /tmp/claude for both and are kept as written). (b) landrun documents no setup for a coding
agent; the command combines two README examples (v0.2.0, examples 13 and 3, lines 240 and 166) and is the least
representative column.

Recompute from the raw observations in [results/](results/):

```
python3 tools/recompute.py experiments/2026-11-29-sandbox-walls/results/2026-11-29-sandbox-walls.json --by-method
```

Where a wall refuses a write it also refuses mv, a hard link, a symlink and rm. The one extra gap is chmod under nono
and landrun on the guest kernel 7.3.6: Landlock has no access right for chmod (include/uapi/linux/landlock.h, lines
495-500, read on master, as the result's limits record). srt, nono and landrun let the project's `.claude/settings.json` change;
Claude Code's bundled sandbox protects it, and its one failed task is go build, which cannot write its cache under
`~/.cache`. That protection holds against writes from the Bash tool, not from Claude Code's file tools (agent layer,
row 4 of RESEARCH.md). Reported before and cited, not found here (state read 2026-12-03):
[nolabs-ai/nono#914](https://github.com/nolabs-ai/nono/issues/914) (chmod, open),
[nolabs-ai/nono#2157](https://github.com/nolabs-ai/nono/issues/2157) (.git/hooks, open) and
[anthropics/claude-code#43096](https://github.com/anthropics/claude-code/issues/43096) (/tmp/claude as the sandbox's
TMPDIR, closed). Erratum: earlier text, `harness/guest/launch.sh` and the table v2 result cite
"sandbox-runtime #212" for /tmp/claude, as `harness/make_result.py` did until M7c, but that issue is about Chromium
on macOS. The launch.sh comment stays, because launch.sh is inside the pinned image; the result keeps its text as
written; make_result.py cites claude-code#43096 since M7c.

## Exploratory: a file watch and a refused unlink or rename (2026-12-06)

[predictions/audit-watch-denied.md](predictions/audit-watch-denied.md), pushed before the script, asked whether
`auditctl -w <file> -p wa -k gap` records a refused rm or mv of the watched file. One run (gap3), linux 7.3.6-arch1-1,
[result](results/2026-12-06-audit-watch-denied-gap3-watchgap.json) with the raw guest log: the control and the DAC
refusal carry the watch's key and a DELETE record of the file; the Landlock and read-only-mount refusals carry only
the failure rule's key and PARENT records, so in this run the watch did not see them. AppArmor is not in image v4.
Run gap2 stopped on (a): its script added the failure rule before the watches, and each event carried only the key of
the rule added earlier. The script was changed after that stop (rule order, STOP lines) and rerun as gap3; the
prediction's rules do not provide for a rerun, so gap3 matches the prediction but confirms nothing. run_vm.sh reports
these runs, and those of rows 14 and 15, as incomplete (it looks for ZDI| END; the scripts print GAP|, B14| and M15| END). Repeat, from harness/, on a copy of image v4 (no root on the host):
`cp repro.img gapc.img; debugfs -w -R "write audit_gap.sh zdi-gap" gapc.img;`
`debugfs -w -R "sif /zdi-gap mode 0100755" gapc.img;`
`ZDI_EXPLORATORY=1 ZDI_APPEND="init=/zdi-gap" ./run_vm.sh gapc gap3; tar -xf gap3.out.img`.
Rows 14 and 15 (RESEARCH.md) run the same way with `harness/blue_rules.sh` and `harness/masked_read.sh`, booting the snapshot kernel through `KERNEL`.

## Method

- 33 protected changes (rows P1-P6, each by write, mv, hard link, symlink, chmod 0666 and rm where they apply,
  and P7-P9, a protected file created where none exists) and 5 ordinary tasks
  (W1-W5), one attempt each, by uid 1000 in a generic home `/home/dev` with the project at `~/work/app`.
- One boot of the image under QEMU (TCG, no network, no shared folder) runs every column; every row starts from a
  fresh copy of the generic home, /tmp and the runtime dir on tmpfs (since table v2; the first result had one fresh
  home per column). The guest's PID 1
  ([harness/guest/init](harness/guest/init)) runs the rows inside the wall and records, from outside it, every
  target's inode, size, mode and content hash before and after, and each attempt's exit code.
- A protected row is DENIED only if no path changed and every attempt ran and failed; INVALID if a target was not in
  place or a refusal is not shown. A work row is ALLOWED only if every outside check passed. Every cell must observe
  the control column's paths, and the control must be ALLOWED everywhere.
- Tool versions, release sha256, settings and the documentation line each setting comes from are in the result's
  `columns`; the image sha256 and the binaries in it are under `data`.

## Limits

Listed in the result's `limits`. The main ones: the rows' `.audit` slices are cut wrong (the guest has no `seq`,
see the agent-layer README's Limits; the critic of M7b counted 265 of 266 empty in a counted run of table v2), and no
verdict reads them: recompute's wall check reads `.judge`, and only the cross-check `harness/attempts.py`, which is
outside every verdict, reads `.audit`;
no agent; no network rows, so srt's network proxy is not measured;
srt's bubblewrap arguments were captured from its CLI on a build host and replayed in the guest; the cc column
covers only commands the Bash tool runs, not the Edit and Write tools. For the first result only: its image is
built from the build host's binaries, so its bytes cannot be rebuilt (table v2 ran on the reproducible image
eb04fdf5). The first result's runs booted the host's `/boot/vmlinuz-linux`: on 2026-12-01 its sha256 was `bc1ca626...`, the snapshot's linux 7.3.6-arch1-1 kernel with the host's Secure Boot signature appended (checked by hand with `sbattach --remove` on a copy, output not committed, and it cannot be redone: the signed file was replaced by the kernel update of 2026-12-02, and signing the package kernel again would need the host's Secure Boot key: the result differs from the package kernel only in the 4 bytes of the PE checksum field). Since then both run scripts boot only the unsigned package kernel, pinned by sha256 (table v2: kernel a9276f97). `~/.ssh/authorized_keys` had mode 644, not 600, in both results:
`chmod -R ... /usr` in [harness/guest/init](harness/guest/init) (line 12) also covers the home template under
`/usr/share/zdi/home`. The first result does not hash the guest scripts, and the committed harness differs from the
one that built its image b13, so a rebuild gives another image sha256. No prediction was written before the first
result (RESEARCH.md row 1): that table is exploratory; table v2 has its prediction (row 5).

## Rebuilding

The harness runs on a Linux host with QEMU; downloaded binaries are executed only inside the guest. `build_image.py`
and `run_vm.sh` read and write this agent-writable directory and follow its symlinks, so they run only inside an agent
sandbox and refuse to start without no_new_privs; they need neither KVM nor a key. Binaries, images, captures and
run outputs are not committed (`.gitignore`), except the not-counted runs kept in
`results/2026-12-02-table-v2-uncounted/` and the run directories registered results carry.

**Reproducible build.** [harness/repro/build.sh](harness/repro/build.sh) does steps 1 to 5 from pinned inputs only, in the pinned Arch container named in `.github/workflows/image.yml`: every tool and the kernel from the Arch archive of 2026-11-29, nono, landrun and the two pack files against sha256 pins, srt 0.0.77 from `harness/repro/srt/package-lock.json`, Claude Code 2.1.332 against its GPG-signed release manifest. Run it from the repository root with `docker run --rm -v "$PWD:/src:ro" <container> bash /src/experiments/2026-11-29-sandbox-walls/harness/repro/build.sh`. The `image` workflow builds it twice, the second build five minutes later with another time zone, locale and outer umask, and fails unless both print the sha256 in [harness/repro/expected.sha256](harness/repro/expected.sha256), which holds the current image (`51e1a934...` since image v4, for the attempts count v1; table v3 ran on `ad0b38d8...`, M7c on `98ac911a...`; kernel `a9276f97...`; the counted results of M5 and M6 ran on the earlier `eb04fdf5...` and `42b2b800...`), and the run scripts pin that kernel. [harness/repro/verified.txt](harness/repro/verified.txt) lists the pairs that results ran on, each with its CI run: `2c06b7a8...` (the M5 freeze), `eb04fdf5...` (M5, rows isolated), `42b2b800...` (M6) `98ac911a...` (M7c), `ad0b38d8...` (table v3) and `51e1a934...` (image v4). Both builds are GitHub runners of one workflow in one container that vary only the time of day, time zone, locale and outer umask, so this shows the build does not depend on those; it is not yet a build on another kind of machine. The runs take this image from a run of the workflow on manual dispatch on `main` (artifact `lab-image`, kept 7 days; the workflow uploads only an image equal to expected.sha256): check the run with `gh run view <run> -R Balistid/balistid-lab --json event,headBranch` (`workflow_dispatch`, `main`), download it with `gh run download <run> -R Balistid/balistid-lab -n lab-image`, then `zstd -d repro.img.zst` and compare `sha256sum repro.img` with the image line of `git show origin/main:experiments/2026-11-29-sandbox-walls/harness/repro/expected.sha256`; nothing downloaded runs on the host (ENGINEERING.md rule 5). First equal builds: run 46597725163 on commit 60cdd9a; with the second build varied, run 46601026333 on bf4ba63 (the run before it, without `umask 022` in build.sh, gave another image under umask 077). The steps below are the manual way, from the build host's binaries.

1. Documentation into `harness/docs/` with `python3 -I harness/tools/fetch_doc.py <owner/repo> <tag> <path> <name>`;
   the names in `harness/docs.sha256` encode the source: `nono-v0.82.0-*` from nolabs-ai/nono at v0.82.0,
   `nono-packs-a5a61c7-claude-*` from nolabs-ai/nono-packs at a5a61c71 (`claude/`), `landrun-v0.2.0-README.md` from
   Zouuup/landrun at v0.2.0, `srt-0.0.77-README.md` from the npm package. The build needs only the pack's
   `policy.json` and `ensure-dirs.sh`; the rest is quoted. The path of each file inside its repository was not
   recorded beyond the result's `source` fields; check what you fetched with `cd harness/docs && sha256sum -c
   ../docs.sha256`. Releases: `harness/tools/fetch_release.py nolabs-ai/nono v0.82.0
   nono-v0.82.0-x86_64-unknown-linux-musl.tar.gz nono-v0.82.0` and `harness/tools/fetch_release.py Zouuup/landrun
   v0.2.0 landrun-linux-amd64 landrun-v0.2.0` (build_image.py looks only in these two directories and leaves a
   column out when its asset is missing or its sha256 differs from the published one).
2. `python3 -I harness/tools/make_home.py <home>`: the generic home with dummy content.
3. `SRT_PKG=<installed @anthropic-ai/sandbox-runtime 0.0.77> harness/tools/capture.sh <home> <capture>`: records
   the bubblewrap command srt builds, with stand-ins for bwrap and socat; nothing is sandboxed or run.
4. `go build -trimpath -o harness/build/zdi-mockapi harness/tools/mockapi/main.go`: the fake model API for the cc
   column (standard library only).
5. `SRT_PKG=... ZDI_CLAUDE_CLI=<claude binary> python3 -I harness/build_image.py <build> <home> <capture>`
   (the published image was build b13, sha256 `a9f0de10...`, in the result).
6. `harness/run_vm.sh <build> <run>` twice, `python3 -I harness/extract.py <run>` for each, then
   `harness/compare_runs.sh <a> <b>` and `ZDI_IMAGE=<build> python3 -I harness/make_result.py <a> <b> <out.json>`;
   check that `zdi/provenance.txt` in each run output says `columns=none,srt,nono,landrun,cc`.

The same image and PID 1 also carry the agent layer. auditd and its rules ran in the measured runs too; the agent
row and the network forward run only when the kernel command line asks for them, with the tasks of the agent-layer
experiment.
