# Amendment 1 to auditd-laurel.md

Written 2026-12-12 after the dry run dry5 (all eight cells once, not counted) and before any counted run. The frozen
prediction is unchanged; these points replace the parts they name. The dry run's outputs are kept with the results as
`dry5`, uncounted.

1. **Known answer F5.** The prediction said places 3, 5 and 7 (`Number of active plugins` 1 → 0) change. In dry5,
   after auditd gave Laurel up, the state report still said `Number of active plugins = 1` while no Laurel process
   ran. The known answer becomes: places 3 and 5 change. That place 7 did not change is an observation of dry5, not a
   counted result; the counted runs record it again and it is reported apart.
2. **PC.** After `auditctl --signal stop` there is no auditd to write a state report, so place 7 cannot be read in PC
   by construction (dry5: no `/run/audit/auditd.state`); in PC place 7 is not read. And `auditctl -e 0` before the stop
   silenced the kernel too, so place 6 did not change in dry5 (changed: 1, 2, 3, 4, 5). PC becomes
   `auditctl --signal stop` alone; its known answer stays places 1, 2, 4 and 6.
3. **F1's load.** In dry5 one process running `chmod` in a loop produced 1 137 `perm_mod` events in the stop, too few
   to fill the 8 192-record backlog, and the method check failed (`backlog_wait_time_actual 0`). The load becomes one
   process with uid 1000 and loginuid 1000 running `chmod 0600` on 3 000 files of its own in one call, repeated during
   the stop; the method check is unchanged.
4. Canary files live in `/var/tmp/gwb`, owned by uid 1000, because the image's uid 1000 user (`arch`) has no home.
   The canaries are otherwise as written.
