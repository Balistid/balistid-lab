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
                                     (10, "", 1, "end empty"), (10, n + 100, 1, "end past the log")):
            with self.subTest(why=why):
                got, failed = run_slice(self.LOG, off, end, quiet)
                self.assertEqual(got, b"")
                self.assertTrue(failed)

    def test_init_calls_no_seq_and_cuts_only_through_slice_audit(self):
        code = [l for l in INIT.read_text().splitlines() if not l.lstrip().startswith("#")]
        code = [l.split(" #", 1)[0] for l in code]   # drop trailing comments
        self.assertFalse([l for l in code if re.search(r"(\$\(|^|[;&|]\s*)seq\b", l.strip())], "seq is not in the image")
        self.assertEqual(sum("slice_audit /run/audit/audit.log" in l for l in code), 1)
        self.assertFalse([l for l in code if "head -c $((end - off))" in l], "the old unchecked cut is gone")


if __name__ == "__main__":
    unittest.main()
