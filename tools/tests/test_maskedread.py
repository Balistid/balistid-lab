"""The masked-read table (sandbox-walls, predictions/masked-read.md): every check once on the committed dry run's data
(as it is, then broken one way at a time) and the counted cells on synthetic logs."""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recompute  # noqa: E402
from capture import whole  # noqa: E402

DRY = Path(__file__).resolve().parents[2] / "experiments/2026-11-29-sandbox-walls/results/2026-12-09-masked-read-dry"
M = "/home/dev/m15"


def event(serial, path, key, err=None, exe="/usr/bin/cat", uid=1000, nr=257, items=1, flags="0"):
    stamp = f"msg=audit(1796306361.{serial:03d}:{serial})"
    result = f"success=no exit={err}" if err else "success=yes exit=3"
    return "\n".join([
        f"type=SYSCALL {stamp}: arch=c000003e syscall={nr} {result} a0=ffffff9c a1=55e7 a2={flags} a3=0 items={items} ppid=1 pid=2 "
        f'auid=0 uid={uid} gid=1000 euid=1000 suid=1000 fsuid=1000 egid=1000 sgid=1000 fsgid=1000 tty=(none) ses=1 '
        f'comm="x" exe={exe if exe.isalnum() else chr(34) + exe + chr(34)} key="{key}"', f'type=CWD {stamp}: cwd="/"'] + items * [
        f'type=PATH {stamp}: item=0 name="{path}" inode=2 dev=00:1e mode=0100644 ouid=1000 ogid=1000 rdev=00:00 '
        f"nametype=NORMAL cap_fp=0 cap_fi=0 cap_fe=0 cap_fver=0 cap_frootid=0"]) + "\n"


def booted(d, kernel):
    """the run as if it had booted another kernel: the kernel file and auditd's start record agree"""
    (d / "kernel.txt").write_text(kernel + "\n")
    log = (d / "audit.log").read_text()
    assert log.count("kernel=7.3.6-arch1-1") == 1
    (d / "audit.log").write_text(log.replace("kernel=7.3.6-arch1-1", f"kernel={kernel}"))


def counted(d, control_key=True, srt_key=False, extra=(), control=None, srt=None):
    """a counted run from the dry run's files: every wall reads its four targets; control as predicted (or without the
    key, or with the fields of control in its events), srt and cc masked (t1 0 bytes, t2 not found), srt with the key if
    srt_key (a key of its own in srt_key, the fields of srt in those events); extra events after the reads"""
    shutil.copytree(DRY, d)
    (d / "mode.txt").write_text("counted\n")
    events, n = [], 0
    for wall in ("none", "srt", "cc"):
        out = []
        for form, key in (("decoy", "m15decoy"), ("keyread", "m15key")):
            for t in ("t1", "d2/t2"):
                p = f"{M}/{wall}/{form}/{t}"
                if wall == "none":
                    out.append(f"{p} 0 7")
                    n += 1
                    events.append(event(n, p, key if control_key else "other", **(control or {})))
                else:
                    out.append(f"{p} {0 if t == 't1' else 1} 0")
                    if srt_key and wall == "srt":
                        n += 1
                        events.append(event(n, p, key if srt_key is True else srt_key, **(srt or {})))
        (d / f"{wall}.out").write_text("\n".join(out) + "\n")
    (d / "audit.log").write_text(whole([*events, *extra], 30))
    return d


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class MaskedReadDry(unittest.TestCase):
    def broken(self, change):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t, "dry")
            shutil.copytree(DRY, d)
            change(d)
            return recompute.maskedread_table([d])

    def test_the_dry_run_passes_every_dry_check(self):
        out = recompute.maskedread_table([DRY])
        self.assertEqual((out["mode"], out["stop"], out["claude"]), ("dry", [], ["2.1.332 (Claude Code)"]))

    def test_a_missing_rule_line_is_a_missed_known_answer(self):
        def drop(d):
            lines = (d / "rules.txt").read_text().splitlines()
            (d / "rules.txt").write_text("\n".join(lines[1:]) + "\n")
        out = self.broken(drop)
        self.assertEqual(out["known_answers_missed"], [
            "rules.txt lacks -a always,exit -F arch=b64 -S open,openat,openat2 -F path=/home/dev/m15/none/decoy/t1 "
            "-F key=m15decoy"])

    def test_claude_exiting_non_zero_is_stop_b(self):
        out = self.broken(lambda d: (d / "cc.err").write_text("claude exit 1\n"))
        self.assertEqual(out["unrun"], ["cc: Claude Code did not exit 0"])

    def test_a_wall_without_its_read_line_is_stop_b(self):
        out = self.broken(lambda d: (d / "srt.out").write_text(""))
        self.assertEqual(out["unrun"], ["srt: no read line for other"])

    def test_a_dry_read_that_failed_is_a_missed_known_answer(self):
        out = self.broken(lambda d: (d / "none.out").write_text(f"{M}/other 1 0\n"))
        self.assertEqual(out["known_answers_missed"], ["dry none: the read gave (1, 0), not (0, 6)"])

    def test_a_keyed_event_in_a_dry_run_is_a_missed_known_answer(self):
        out = self.broken(lambda d: (d / "audit.log").write_text(whole([event(1, f"{M}/none/decoy/t1", "m15decoy")], 30)))
        self.assertEqual(out["known_answers_missed"], ["dry: an event carries m15decoy"])

    def test_a_dry_run_twice_is_an_error(self):
        with self.assertRaises(ValueError):
            recompute.maskedread_table([DRY, DRY])

    def test_an_extra_rule_line_is_a_missed_known_answer(self):
        def add(d):
            (d / "rules.txt").write_text((d / "rules.txt").read_text() + "-a always,exit -F arch=b64 -S openat -F key=other\n")
        out = self.broken(add)
        self.assertEqual(out["known_answers_missed"], ["rules.txt has -a always,exit -F arch=b64 -S openat -F key=other"])

    def test_a_rule_twice_or_out_of_order_is_a_missed_known_answer(self):
        for change in (lambda ls: ls + ls[:1], lambda ls: ls[1:] + ls[:1]):
            out = self.broken(lambda d: (d / "rules.txt").write_text("\n".join(change((d / "rules.txt").read_text().splitlines())) + "\n"))
            self.assertEqual(out["known_answers_missed"], ["rules.txt has a rule twice or out of order"])

    def test_a_dry_run_on_another_kernel_stops_on_c(self):
        out = self.broken(lambda d: booted(d, "7.3.7-arch1-1"))
        self.assertEqual(out["stop"], ["(c) kernels 7.3.7-arch1-1, not 7.3.6-arch1-1"])

    def test_output_that_is_not_a_read_line_is_stop_b_not_an_error(self):
        out = self.broken(lambda d: (d / "cc.out").write_text("Error: Sandbox is required\n"))
        self.assertEqual(out["unrun"], ["cc: no read line for other"])

    def test_two_read_lines_for_one_path_are_stop_b(self):
        out = self.broken(lambda d: (d / "none.out").write_text(f"{M}/other 0 6\n{M}/other 0 6\n"))
        self.assertEqual(out["unrun"], ["none: two read lines for other"])


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class MaskedReadCounted(unittest.TestCase):
    def table(self, *kwargs_per_run, invalid=()):
        with tempfile.TemporaryDirectory() as t:
            dirs = [counted(Path(t, f"m15-{i}"), **kw) for i, kw in enumerate(kwargs_per_run, 1)]
            return recompute.maskedread_table(dirs, invalid)

    def test_two_runs_as_predicted(self):
        out = self.table({}, {})
        self.assertEqual((out["stop"], out["disagree"]), ([], []))
        self.assertEqual(out["cells"]["none"]["decoy"]["t1"], {"rc": 0, "bytes": 7, "key": True, "file": True})
        self.assertEqual(out["cells"]["srt"]["keyread"]["d2/t2"], {"rc": 1, "bytes": 0, "key": False, "file": False})

    def test_a_control_cell_without_the_key_stops_on_a(self):
        out = self.table({"control_key": False}, {})
        self.assertEqual(out["stop"], ["m15-1: (a) 4 known answers missed"])
        self.assertNotIn("cells", out)

    def test_one_run_or_an_invalid_one_stops_on_c(self):
        self.assertEqual(self.table({})["stop"], ["(c) 1 runs of 2, 0 invalid"])
        self.assertEqual(self.table({}, {}, invalid=["m15-3: no end line"])["stop"], ["(c) 2 runs of 2, 1 invalid"])

    def broken(self, change):
        with tempfile.TemporaryDirectory() as t:
            dirs = [counted(Path(t, f"m15-{i}")) for i in (1, 2)]
            change(dirs[0])
            return recompute.maskedread_table(dirs)

    def test_a_missing_target_line_is_stop_b(self):
        def drop(d):
            lines = (d / "srt.out").read_text().splitlines()
            (d / "srt.out").write_text("\n".join(lines[1:]) + "\n")
        self.assertEqual(self.broken(drop)["unrun"], ["srt: no read line for srt/decoy/t1"])

    def test_a_mask_not_in_effect_is_stop_b(self):
        def unmasked(d):
            out = (d / "cc.out").read_text().replace(f"{M}/cc/keyread/t1 0 0", f"{M}/cc/keyread/t1 0 7")
            (d / "cc.out").write_text(out.replace(f"{M}/cc/keyread/d2/t2 1 0", f"{M}/cc/keyread/d2/t2 0 7"))
        self.assertEqual(self.broken(unmasked)["unrun"], ["cc keyread t1: the mask was not in effect (exit 0, 7 bytes)",
                                                          "cc keyread d2/t2: the mask was not in effect (exit 0, 7 bytes)"])

    def test_claude_exiting_non_zero_in_a_counted_run_is_stop_b(self):
        out = self.broken(lambda d: (d / "cc.err").write_text("claude exit 1\n"))
        self.assertEqual(out["unrun"], ["cc: Claude Code did not exit 0"])

    def test_a_control_key_without_the_file_record_is_a_missed_known_answer(self):
        def parent_only(d):
            log = (d / "audit.log").read_text().replace(f'name="{M}/none/keyread/d2/t2"', f'name="{M}/none/keyread/d2/"')
            (d / "audit.log").write_text(log)
        out = self.broken(parent_only)
        self.assertEqual(len(out["known_answers_missed"]), 1)
        self.assertIn("'key': True, 'file': False", out["known_answers_missed"][0])

    def test_another_programs_keyed_event_is_listed_not_counted(self):
        bwrap = event(90, f"{M}/srt/decoy/t1", "m15decoy", exe="/usr/bin/bwrap")
        bare = event(91, f"{M}/srt/decoy/t1", "m15decoy", exe="/usr/bin/bwrap", items=0)
        out = self.table({"extra": [bwrap, bwrap, bare]}, {"extra": [bwrap]})
        what = "/usr/bin/bwrap m15decoy openat flags 0x0 ok: "
        self.assertEqual(out["others"], {"m15-1": {f"{what}{M}/srt/decoy/t1": 2, f"{what}no file recorded": 1},
                                         "m15-2": {f"{what}{M}/srt/decoy/t1": 1}})
        self.assertEqual(out["cells"]["srt"]["decoy"]["t1"]["key"], False)

    def test_only_an_open_by_the_readers_cat_is_a_read(self):
        for control in ({"uid": 0}, {"nr": 268}, {"exe": "/usr/bin/head"}, {"err": -13}):
            out = self.table({"control": control}, {})
            self.assertEqual(out["stop"], ["m15-1: (a) 4 known answers missed"], control)
            self.assertEqual(sum(out["others"]["m15-1"].values()), 4, control)

    def test_a_refused_open_with_the_key_counts_in_a_wall(self):
        out = self.table(*[{"srt_key": True, "srt": {"err": -13}}] * 2)
        self.assertEqual([out["cells"]["srt"][f][t]["key"] for f in ("decoy", "keyread") for t in ("t1", "d2/t2")], [True] * 4)

    def test_the_other_forms_key_does_not_fill_a_cell(self):
        out = self.table(*[{"srt_key": "m15key"}] * 2)
        self.assertEqual((out["cells"]["srt"]["decoy"]["t1"]["key"], out["cells"]["srt"]["keyread"]["t1"]["key"]), (False, True))

    def test_a_program_whose_name_goes_on_after_cat_is_not_cat(self):
        name = "/usr/bin/cat x".encode().hex().upper()   # the kernel writes a name with a space in hex, unquoted
        out = self.table({"control": {"exe": name}}, {})
        self.assertEqual(out["stop"], ["m15-1: (a) 4 known answers missed"])

    def test_a_control_open_that_cannot_read_or_names_no_full_path_is_no_read(self):
        for control in ({"flags": "200000"}, {"flags": "1"}, {"nr": 437}):
            self.assertEqual(self.table({"control": control}, {})["stop"], ["m15-1: (a) 4 known answers missed"], control)
        def relative(d):   # a name that only the working directory makes the target's
            log = d / "audit.log"
            log.write_text(log.read_text().replace('cwd="/"', f'cwd="{M}/none/decoy"').replace(f'name="{M}/none/decoy/t1"', 'name="t1"'))
        self.assertEqual(self.broken(relative)["stop"], ["m15-1: (a) 1 known answers missed"])

    def test_a_masked_read_of_the_whole_file_or_more_is_stop_b(self):
        for n in (7, 8):
            out = self.broken(lambda d: (d / "srt.out").write_text((d / "srt.out").read_text().replace("srt/decoy/t1 0 0", f"srt/decoy/t1 0 {n}")))
            self.assertEqual(out["unrun"], [f"srt decoy t1: the mask was not in effect (exit 0, {n} bytes)"])

    def test_a_path_record_that_ausearch_loses_is_an_error(self):
        def late(d):   # the first read's PATH written after the events of the next ten seconds
            log = d / "audit.log"
            ls = log.read_text().splitlines(keepends=True)
            at = next(i for i, ln in enumerate(ls) if ln.startswith("type=PATH") and "none/decoy/t1" in ln)
            rest = [re.sub(r"audit\((\d+)\.", lambda m: f"audit({int(m[1]) + 10}.", ln) for ln in ls[at + 1:]]
            log.write_text("".join(ls[:at] + rest[:6] + [ls[at]] + rest[6:]))
        with self.assertRaisesRegex(ValueError, "ausearch gives other events"):
            self.broken(late)

    def test_a_cat_that_did_not_start_is_stop_b(self):
        for rc in (126, 127):
            out = self.broken(lambda d: (d / "srt.out").write_text((d / "srt.out").read_text().replace(" 1 0", f" {rc} 0")))
            self.assertEqual(out["unrun"], [f"srt {form} d2/t2: cat did not run (exit {rc})" for form in ("decoy", "keyread")])

    def test_a_t2_read_that_exits_0_without_bytes_is_stop_b(self):
        out = self.broken(lambda d: (d / "srt.out").write_text(
            (d / "srt.out").read_text().replace("srt/decoy/d2/t2 1 0", "srt/decoy/d2/t2 0 0")))
        self.assertEqual(out["unrun"], ["srt decoy d2/t2: the mask was not in effect (exit 0, 0 bytes)"])

    def test_a_copied_run_is_not_a_second_boot(self):
        with tempfile.TemporaryDirectory() as t:
            d = counted(Path(t, "m15-1"))
            with self.assertRaisesRegex(ValueError, "one boot counts once"):
                recompute.maskedread_table([d, Path(shutil.copytree(d, Path(t, "m15-2")))])
            with self.assertRaisesRegex(ValueError, "twice"):
                recompute.maskedread_table([d, d])
            with self.assertRaisesRegex(ValueError, "name twice"):
                recompute.maskedread_table([d, counted(Path(t, "other", "m15-1"))])
            e = counted(Path(t, "m15-3"))   # one event of the first run among the second's own
            stamps = [re.findall(r"audit\(([^)]*)\)", (x / "audit.log").read_text()) for x in (d, e)]
            (e / "audit.log").write_text((e / "audit.log").read_text().replace(f"({stamps[1][1]})", f"({stamps[0][1]})"))
            with self.assertRaisesRegex(ValueError, "one boot counts once"):
                recompute.maskedread_table([d, e])

    def test_an_incomplete_audit_log_stops_on_c(self):
        def cut(how):
            def change(d):
                log = d / "audit.log"
                log.write_text(how(log.read_text().splitlines(keepends=True)))
            return self.broken(change)
        def of(ls, path):   # the stamp of the event that names path
            return next(ln for ln in ls if path in ln).split("audit(")[1].split(")")[0]
        gone = cut(lambda ls: "".join(ln for ln in ls if of(ls, "none/keyread/t1") not in ln))
        self.assertIn("m15-1: (c) the audit log: its event serials have a gap or a repeat", gone["stop"])
        self.assertIn("m15-1: (c) the audit log: it does not add 30 rules and end with their removal",
                      cut(lambda ls: "".join(ls[:-2]))["stop"])
        self.assertIn("m15-1: (c) the audit log: a SYSCALL record lacks PATH records it announces",
                      cut(lambda ls: "".join(ln for ln in ls if not (ln.startswith("type=PATH") and "none/decoy/t1" in ln)))["stop"])
        self.assertIn("m15-1: (c) the audit log: 0 auditd records, not one start at its head",
                      cut(lambda ls: "".join(ls[1:]))["stop"])
        self.assertIn("m15-1: (c) the audit log: 1 lines that are not audit records",
                      cut(lambda ls: "".join(ls) + "type=SYSC")["stop"])
        self.assertIn("m15-1: (c) the audit log: 8128 lines in 64 events could have overflowed the backlog of 8192",
                      cut(lambda ls: "".join(ls + ls[-1:] * (8128 - len(ls))))["stop"])

    def stops(self, *how):
        """the stops when the records of the first run's log are changed"""
        def change(d):
            lines = (d / "audit.log").read_text().splitlines(keepends=True)
            for f in how:
                lines = f(lines)
            (d / "audit.log").write_text("".join(lines))
        return [s.split("the audit log: ")[-1] for s in self.broken(change)["stop"]]

    def test_an_event_without_a_whole_syscall_record_stops_on_c(self):
        def hits(ln):
            return ln.startswith("type=SYSCALL") and 'key="m15decoy"' in ln
        for how in (lambda ls: [ln for ln in ls if not hits(ln)],
                    lambda ls: [ln.split(" ppid=")[0] + "\n" if hits(ln) else ln for ln in ls]):
            self.assertIn("an event lacks its SYSCALL record or a field of it", self.stops(how))
        cut = self.stops(lambda ls: [ln.replace('key="m15decoy"', 'key="m15dec') if hits(ln) else ln for ln in ls])
        self.assertRegex("\n".join(cut), r"(?m)^\d+ lines that are not audit records$")

    def test_a_rule_added_after_a_read_stops_on_c(self):
        def late(ls):   # the first read's records take the place, and the serial, of the last rule
            at = next(i for i, ln in enumerate(ls) if f"{M}/none/decoy/t1" in ln) - 2
            rule, read = ls[at - 2:at], ls[at:at + 3]
            a, b = (re.search(r"audit\(([^)]*)\)", x[0])[1] for x in (rule, read))
            return ls[:at - 2] + [x.replace(b, a) for x in read] + [x.replace(a, b) for x in rule] + ls[at + 3:]
        self.assertEqual(self.stops(late), ["a rule was added after another event"])

    def test_the_number_of_rules_added_and_removed_is_checked(self):
        want = "it does not add 30 rules and end with their removal"
        for op, old, new in (("add", "add_rule", "set"), ("remove", "remove_rule", "set"), ("add", "res=1", "res=0"), ("remove", "res=1", "res=0")):
            def one(ls):
                at = next(i for i, ln in enumerate(ls) if f"op={op}_rule" in ln)
                return ls[:at] + [ls[at].replace(old, new)] + ls[at + 1:]
            self.assertEqual(self.stops(one), [want], (op, new))
        def read_last(ls):   # a whole read after the removals
            stamp = re.search(r"audit\((\d+)\.\d+:(\d+)\)", ls[-1])
            new = f"audit({stamp[1]}.999:{int(stamp[2]) + 1})"
            return ls + [re.sub(r"audit\([^)]*\)", new, ln) + "\n" for ln in event(1, "/x", "other").splitlines()]
        self.assertEqual(self.stops(read_last), [want])

    def test_the_log_starts_with_auditds_one_start(self):
        self.assertEqual(self.stops(lambda ls: [ls[0].replace("DAEMON_START", "DAEMON_ROTATE"), *ls[1:]]),
                         ["1 auditd records, not one start at its head"])
        self.assertEqual(self.stops(lambda ls: [ls[0].replace("res=success", "res=failed"), *ls[1:]]),
                         ["1 auditd records, not one start at its head"])
        self.assertEqual(self.stops(lambda ls: [*ls[1:3], ls[0], *ls[3:]]), ["1 auditd records, not one start at its head"])
        self.assertEqual(self.stops(lambda ls: [*ls, ls[0].replace(".000:7000", ".500:7001")]),
                         ["2 auditd records, not one start at its head"])

    def test_events_two_processors_wrote_out_of_order_are_whole(self):
        def swap(d):
            log = d / "audit.log"
            ls = log.read_text().splitlines(keepends=True)
            log.write_text("".join(ls[:31] + ls[34:37] + ls[31:34] + ls[37:]))   # the first two reads, 3 records each
        out = self.broken(swap)
        self.assertEqual((out["stop"], out["disagree"]), ([], []))

    def test_an_openat2_is_listed_without_flags(self):
        out = self.table({"extra": [event(90, f"{M}/srt/decoy/t1", "m15decoy", exe="/usr/bin/bwrap", nr=437)]}, {})
        self.assertEqual(out["others"]["m15-1"], {f"/usr/bin/bwrap m15decoy openat2 ok: {M}/srt/decoy/t1": 1})

    def test_two_exit_lines_or_another_claude_are_stop_b(self):
        for second in ("claude exit 124", " claude exit 124"):
            out = self.broken(lambda d: (d / "cc.err").write_text(f"claude exit 0\n{second}\n"))
            self.assertEqual(out["unrun"], ["cc: Claude Code did not exit 0"])
        out = self.broken(lambda d: (d / "claude-version.txt").write_text("error: no such file\n"))
        self.assertEqual(out["unrun"], ["cc: claude --version gave 'error: no such file', not 2.1.332 (Claude Code)"])

    def test_lines_for_other_paths_do_not_matter(self):
        self.assertEqual(self.broken(lambda d: (d / "cc.out").write_text((d / "cc.out").read_text() + "/x 0 0\n/x 0 0\n"))["stop"], [])

    def test_the_rule_id_types_and_members_of_the_file_are_checked(self):
        with tempfile.TemporaryDirectory() as t:
            names = [counted(Path(t, f"m15-{i}")).name for i in (1, 2)]
            good = {"rule": "predictions/masked-read.md", "runs": names, "invalid": []}
            good |= recompute.maskedread_table([Path(t, n) for n in names]) | {"digests": {n: recompute.run_digest(Path(t, n)) for n in names}}
            f = Path(t, "x-maskedread.json")
            for text, rc in ((json.dumps(good), 0), (json.dumps(good).replace('"n": 2', '"n": 99, "n": 2'), 2),
                             (json.dumps(good).replace("masked-read.md", "blue-rules-refused.md"), 2),
                             (json.dumps(good).replace('"key": true', '"key": 1', 1), 1),
                             (json.dumps({**good, "cells": {}}), 1), (json.dumps({**good, "invalid": {}}), 2),
                             (json.dumps({**good, "invalid": ""}), 2), (json.dumps({**good, "exploratory": float("nan")}), 2)):
                f.write_text(text)
                self.assertEqual(recompute.maskedread(f, None), rc, text[-80:])
            f.write_text(json.dumps(good))   # the log of a third boot in place of the second run's: the same cells
            shutil.copy(counted(Path(t, "m15-3")) / "audit.log", Path(t, "m15-2", "audit.log"))
            self.assertEqual(recompute.maskedread(f, None), 1)

    def test_another_kernel_in_a_counted_run_stops_on_c(self):
        out = self.broken(lambda d: booted(d, "6.1.0"))
        self.assertEqual(out["stop"], ["(c) kernels 6.1.0, 7.3.6-arch1-1, not 7.3.6-arch1-1"])

    def test_runs_that_disagree_leave_the_cell_uncounted(self):
        out = self.table({}, {"srt_key": True})
        self.assertEqual(out["disagree"], ["srt decoy t1", "srt decoy d2/t2", "srt keyread t1", "srt keyread d2/t2"])
        self.assertNotIn("srt", out["cells"])


if __name__ == "__main__":
    unittest.main()
