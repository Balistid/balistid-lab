# Who read the decoy: Lab's prediction (2026-12-15 ~10:15, before any run; Blue c77ace2 and Laurel as on gate1, VM, TCG)

One boot, one read a second, 20 reads of one decoy per kind of reader. Replaces v1 (written for Product's run R, which
no longer does this). A read counts by its first record; a record belongs to the read whose time window holds it.

| kind of reader | reader named | right parent named | unit in the record |
|---|---|---|---|
| svc-main: cat is a service's main process, gone at once | 20 | 18 or more (systemd) | 19 or more |
| svc-child: cat is a short bash's child, both gone at once | 20 | 10 or fewer | 18 or more |
| scope-child: the same in a scope | 20 | 10 or fewer | 0 |
| kept-parent: a running process starts a short cat (as an agent does) | 20 | 20 | 0 |
| kept-reader: the running process reads itself | 20 | 20 | 0 |

Control: 0 records in 10 s without a read; 0 failed reads.
Delay, median: event to auditd's log under 0.5 s; event to Laurel's log 1 to 3 s; Laurel's log to the service's line 0.3
to 1 s (it polls once a second); whole under 4 s. Confidence low: nobody has split it before.
Void: the service not active, a kind of reader with under 18 successful reads, or no time stamps.
