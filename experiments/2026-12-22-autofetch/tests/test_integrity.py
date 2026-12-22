import contextlib, io, json, subprocess, sys, unittest
from fixture import *
import integrity

S = lambda c: "sha512-" + c * 86 + "=="
K = "make-fetch-happen:request-cache:https://registry.npmjs.org/"
REG = {"core": {"versions": {"0.0.0-20250908-4906ddad": {"dist": {"integrity": S("A")}}}},
       "x": {"versions": {"1.0.0": {"dist": {"integrity": S("A")}}}},
       "old": {"versions": {"0.1.0": {"dist": {"shasum": "0" * 40}}}}}
FAKE = ("import io, json, sys, urllib.request\nREG = %r\n"
        "urllib.request.urlopen = lambda req, timeout=0: io.BytesIO(json.dumps(REG[req.full_url.rsplit('/', 1)[1]]).encode())\n"
        "sys.argv = ['integrity.py'] + sys.argv[1:]\nexec(compile(open(%r).read(), 'integrity.py', 'exec'))\n") % (REG, str(B / "integrity.py"))


def old_integrity(run):
    r = subprocess.run([sys.executable, "-I", "-c", FAKE, str(run)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def with_index(d, name, entries, **kw):
    run = mkrun(d, name, **kw)
    idx = run / "out/o/npm-index/aa"; idx.mkdir(parents=True)
    (idx / "f").write_text("\n".join("h\t" + json.dumps(e) for e in entries) + "\n")
    return run


class N10NothingCheckedIsNotZeroOfZero(unittest.TestCase):
    def test_missing_index(self):
        with tmp() as d:
            run = mkrun(d, "c", cell="copilot previous 600 1.0.128")
            rc, out = old_integrity(run)
            self.assertEqual(rc, 0); self.assertIn("sha512 as the registry lists: 0", out)
            r = integrity.check_npm(run, REG)
            self.assertFalse(r["verified"]); self.assertIn("not verified", r["reason"])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(integrity.main([str(run)]), 3)
            self.assertIn("not verified", out.getvalue())

    def test_no_registry_data_is_not_verified(self):
        with tmp() as d:
            run = with_index(d, "n", [{"key": K + "x/-/x-1.0.0.tgz", "integrity": S("A")}])
            self.assertFalse(integrity.check_npm(run)["verified"])


class N11(unittest.TestCase):
    def test_version_with_dash_and_digit(self):
        key = K + "core/-/core-0.0.0-20250908-4906ddad.tgz"
        with tmp() as d:
            run = with_index(d, "a", [{"key": key, "integrity": S("A")}])
            self.assertIn("DIFFERS", old_integrity(run)[1])
            self.assertEqual(integrity.tarball_of(key), ("registry.npmjs.org", "core", "0.0.0-20250908-4906ddad"))
            r = integrity.check_npm(run, REG)
            self.assertEqual((r["ok"], r["differs"], r["verified"]), (1, [], True))

    def test_scoped_name(self):
        self.assertEqual(integrity.tarball_of(K + "@google/gemini-cli/-/gemini-cli-0.74.1.tgz")[1:], ("@google/gemini-cli", "0.74.1"))

    def test_second_entry_with_another_hash_is_not_skipped(self):
        with tmp() as d:
            run = with_index(d, "b", [{"key": K + "x/-/x-1.0.0.tgz", "integrity": S("A")}, {"key": K + "x/-/x-1.0.0.tgz", "integrity": S("B")}])
            self.assertNotIn("DIFFERS", old_integrity(run)[1])
            r = integrity.check_npm(run, REG)
            self.assertEqual((r["ok"], len(r["differs"]), r["conflict"]), (1, 1, [K + "x/-/x-1.0.0.tgz"]))

    def test_other_host_and_registry_without_integrity(self):
        gh = "make-fetch-happen:request-cache:https://codeload.github.com/a/b/tar.gz/main"
        with tmp() as d:
            run = with_index(d, "c", [{"key": gh, "integrity": S("B")}, {"key": K + "old/-/old-0.1.0.tgz", "integrity": S("A")}])
            rc, out = old_integrity(run)
            self.assertNotEqual(rc, 0); self.assertIn("KeyError", out)   # the old script dies on dist.integrity
            r = integrity.check_npm(run, REG)
            self.assertEqual((r["other_host"], r["no_integrity"], r["verified"]), ([gh], [K + "old/-/old-0.1.0.tgz"], False))

    def test_tombstone_is_not_a_tarball(self):
        with tmp() as d:
            run = with_index(d, "t", [{"key": K + "x/-/x-1.0.0.tgz", "integrity": None}])
            r = integrity.check_npm(run, REG)
            self.assertEqual(r["n"], 0)


class N4VendorManifestOfTheDownloadedVersion(unittest.TestCase):
    V = "/home/dev/.local/share/claude/versions/%s"

    def run_with(self, v, sha):
        with tmp() as d:
            run = mkrun(d, "cl", cell="claude previous-native 600 2.1.352", end=[(sha, 326361776, "elf", self.V % v)],
                        post={"2.1.352-manifest.json": json.dumps({"platforms": {"linux-x64": {"checksum": "d" * 64}}})})
            files = [{"path": self.V % v, "sha": sha, "size": 326361776, "kind": "elf"}]
            return integrity.check_claude(run, files)[1], integrity.vendor_checksums(run)

    def test_354_is_checked_against_its_own_manifest(self):
        real = json.loads((B / "claude-manifests/2.1.354-manifest.json").read_text())["platforms"]["linux-x64"]["checksum"]
        res, sums = self.run_with("2.1.354", real)
        self.assertEqual(res[0][1], "OK"); self.assertEqual(sums[real], "2.1.354")
        self.assertNotIn("2.1.354", (B / "integrity.py").read_text())   # the old script never names it

    def test_wrong_sum_is_a_mismatch_and_an_unknown_version_is_unverified(self):
        self.assertEqual(self.run_with("2.1.354", "e" * 64)[0][0][1], "MISMATCH")
        self.assertEqual(self.run_with("2.1.399", "e" * 64)[0][0][1], "UNVERIFIED")

    def test_no_key_means_signature_not_checked(self):
        with tmp() as d:
            old_runs, integrity.RUNS = integrity.RUNS, Path(d) / "none"
            try:
                run = mkrun(d, "k", cell="claude previous-native 600 2.1.352")
                out = integrity.gpg_check(run, integrity.vendor_manifests(run))
            finally: integrity.RUNS = old_runs
            self.assertTrue(out["2.1.354"].startswith("signature not checked"))

    @unittest.skipUnless(integrity.find_key(B) is not None, "no finished run holds the vendor key")
    def test_real_signature_of_354(self):
        out = integrity.gpg_check(B, {"2.1.354": B / "claude-manifests/2.1.354-manifest.json"})
        self.assertIn("GOOD", out["2.1.354"])


if __name__ == "__main__":
    unittest.main()
