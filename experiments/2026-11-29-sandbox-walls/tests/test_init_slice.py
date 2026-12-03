"""PID 1's audit slice (harness/guest/init, slice_audit): a scored slice holds exactly the log's bytes from the
start offset to the end offset, and every other case gives an empty slice plus its -failed marker (M7b F3: the
image had no seq, so the wait for auditd never ran, end stayed -1, and a negative cut passed)."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

INIT = Path(__file__).resolve().parent.parent / "harness" / "guest" / "init"


def slice_audit_function():
    m = re.search(r"^slice_audit\(\) \{.*?^\}$", INIT.read_text(), re.S | re.M)
    assert m, "slice_audit is not in init"
    return m.group(0)


def run_slice(log_bytes, off, end, quiet):
    with tempfile.TemporaryDirectory() as tmp:
        log, out = Path(tmp) / "audit.log", Path(tmp) / "row.audit"
        log.write_bytes(log_bytes)
        script = slice_audit_function() + '\nslice_audit "$1" "$2" "$3" "$4" "$5"\n'
        subprocess.run(["bash", "-c", script, "init", str(log), str(off), str(end), str(quiet), str(out)], check=True)
        failed = Path(str(out) + "-failed").exists()
        return out.read_bytes(), failed


class SliceAudit(unittest.TestCase):
    LOG = b"".join(b"type=SYSCALL msg=audit(1.2:%d): x\n" % i for i in range(10))

    def test_a_quiet_log_gives_exactly_the_bytes_between_the_offsets(self):
        for off, end in ((0, 40), (37, 111), (0, len(self.LOG)), (50, 50)):
            with self.subTest(off=off, end=end):
                got, failed = run_slice(self.LOG, off, end, 1)
                self.assertEqual(got, self.LOG[off:end])
                self.assertFalse(failed)

    def test_every_other_case_is_an_empty_failed_slice(self):
        n = len(self.LOG)
        for off, end, quiet, why in ((10, -1, 1, "end never set (the M5/M6 case)"), (10, 30, 0, "auditd not quiet"),
                                     (40, 30, 1, "end before start"), ("x", 30, 1, "start not a number"),
                                     (10, "", 1, "end empty"), (10, n + 100, 1, "end past the log"),
                                     ("010", "012", 1, "a leading zero (bash would read octal)"),
                                     (" 10", 30, 1, "a space"), (10, "3e1", 1, "not a decimal")):
            with self.subTest(why=why):
                got, failed = run_slice(self.LOG, off, end, quiet)
                self.assertEqual(got, b"")
                self.assertTrue(failed)

    def test_a_missing_log_is_a_failed_slice_even_at_an_empty_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "row.audit"
            script = slice_audit_function() + '\nslice_audit "$1" 0 0 1 "$2"\n'
            subprocess.run(["bash", "-c", script, "init", str(Path(tmp) / "absent.log"), str(out)], check=True)
            self.assertTrue(Path(str(out) + "-failed").exists())

    def wait_loop(self, sizes):
        """run init's wait for auditd with stat answering `sizes` in turn ('fail' = stat fails); returns end, quiet"""
        m = re.search(r"^ *end=-1 quiet=0.*?^ *done$", INIT.read_text(), re.S | re.M)
        assert m, "the wait loop is not in init"
        with tempfile.TemporaryDirectory() as tmp:   # stat runs in $( ), a subshell: its counter lives in a file
            n = Path(tmp) / "n"
            n.write_text("0")
            script = ("sizes=(" + " ".join(sizes) + ")\n"
                      'stat() { local i; i=$(< "$N"); echo $((i + 1)) > "$N"; local s=${sizes[i]:-${sizes[-1]}}; '
                      '[[ $s == fail ]] && return 1; echo "$s"; }\n'
                      "sleep() { :; }\nquiet=1 end=7 off=100\n" + m.group(0) + '\necho "$end $quiet"\n')
            return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True,
                                  env={"N": str(n), "PATH": "/usr/bin:/bin"}).stdout.split()

    def test_the_wait_ends_quiet_only_on_two_equal_sizes(self):
        self.assertEqual(self.wait_loop(["100", "150", "150"]), ["150", "1"])
        self.assertEqual(self.wait_loop([str(100 + i) for i in range(30)])[1], "0")   # never quiet in 20 rounds
        self.assertEqual(self.wait_loop(["fail"])[1], "0")                              # stat failing is not quiet
        self.assertEqual(self.wait_loop(["fail", "fail", "fail"])[1], "0")

    def test_init_calls_no_seq_and_cuts_only_through_slice_audit(self):
        code = [l for l in INIT.read_text().splitlines() if not l.lstrip().startswith("#")]
        code = [l.split(" #", 1)[0] for l in code]   # drop trailing comments
        self.assertFalse([l for l in code if re.search(r"(\$\(|^|[;&|]\s*)seq\b", l.strip())], "seq is not in the image")
        self.assertEqual(sum("slice_audit /run/audit/audit.log" in l for l in code), 1)
        self.assertFalse([l for l in code if "head -c $((end - off))" in l], "the old unchecked cut is gone")
        offs = [l for l in code if re.match(r"\s*off=\$\(stat ", l)]   # a failed stat must not start the slice at 0
        self.assertEqual(len(offs), 1)
        self.assertTrue(offs[0].rstrip().endswith("|| echo none)"), offs[0])


if __name__ == "__main__":
    unittest.main()
