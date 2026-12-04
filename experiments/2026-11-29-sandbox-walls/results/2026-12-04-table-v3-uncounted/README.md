# Table v3: runs not counted (ENGINEERING.md V5)

Both on image `ad0b38d8...` with kernel `a9276f97...`, like the counted runs; each directory holds the run's
`image.txt`, `vm.txt` and serial console (`serial.log`, which carries every verdict line PID 1 printed). Not the runs
of the same names in table v2 (image `eb04fdf5...`, in ../2026-12-02-table-v2-uncounted/).

- **v3expl**: the exploratory run the prediction allows before the counted runs (`ZDI_EXPLORATORY=1`), started
  2026-12-03 21:58. It may only reveal a harness fault; it revealed none.
- **v3locb**: started 2026-12-03 23:42 as the second counted local run. The host was suspended from about 00:18 to
  08:20 on 2026-12-04 while the run was in column nono-hard (the host's journal: "time jump detected (slept
  8h1m57s)"), and it finished after the resume. Before comparing it with any other run, the author decided that a
  run across a host suspend is not counted, whatever it shows; the note of that decision is outside the repository.
  v3loce replaced it. Its verdicts turned out the same as the counted runs' on every cell.
