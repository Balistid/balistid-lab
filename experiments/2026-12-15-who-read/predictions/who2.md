# Run who2: the same reads without the exec rule (written 2026-12-15 ~10:25, before the run)

Same image as who1; the two balistid-exec rules are deleted in the VM before the reads. svc-main is now `cat` itself as
the unit's main process. Question: is the missing exec rule why Product saw "?" for 4 of 6 parents (ticho1)?

| kind of reader | reader named | parent named (not "?") | unit in the record |
|---|---|---|---|
| svc-main | 20 | 18 or more | 18 or more |
| svc-child | 20 | 14 or fewer | 18 or fewer |
| scope-child | 20 | 14 or fewer | 0 |
| kept-parent (bash between) | 20 | 14 or fewer | 0 |
| kept-reader | 20 | 20 | 0 |

The explanation falls if the three groups with a short shell name 18 or more parents of 20 each. Delay as in who1.
Void: exec rules after the deletion are not 0, or the decoy rules are gone.
