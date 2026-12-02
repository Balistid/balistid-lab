"""The image build's fetch scripts: no REST API for a file, a wait on the API's rate limit (shared CI runners)."""
import email.message
import io
import runpy
import shutil
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2] / "experiments" / "2026-11-29-sandbox-walls" / "harness" / "tools"


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def rate_limited(reset):
    headers = email.message.Message()
    headers["X-RateLimit-Remaining"] = "0"
    headers["X-RateLimit-Reset"] = str(reset)
    return urllib.error.HTTPError("https://api.example/", 403, "rate limit exceeded", headers, io.BytesIO(b""))


def run(script, argv, opener, sleeper=None):
    """run a copy of the script in a temp harness, so its output lands there"""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "tools").mkdir()
        (Path(tmp) / "docs").mkdir()
        (Path(tmp) / "downloads").mkdir()
        shutil.copy(TOOLS / script, Path(tmp) / "tools" / script)
        with mock.patch.object(urllib.request, "urlopen", opener), mock.patch.object(sys, "argv", [script, *argv]), \
                mock.patch.object(time, "sleep", sleeper or (lambda s: None)), mock.patch("sys.stdout", io.StringIO()), \
                mock.patch("sys.stderr", io.StringIO()):
            runpy.run_path(str(Path(tmp) / "tools" / script), run_name="__main__")
        return {p.relative_to(tmp).as_posix(): p.read_bytes() for p in Path(tmp).rglob("*") if p.is_file()
                and "tools" not in p.parts}


class FetchDoc(unittest.TestCase):
    def test_a_file_comes_from_raw_at_the_pinned_commit(self):
        urls = []
        def opener(req, timeout=None):
            urls.append(req.full_url)
            return Response(b"pinned bytes")
        files = run("fetch_doc.py", ["owner/repo", "a5a61c71", "claude/policy.json", "out.json"], opener)
        self.assertEqual(urls, ["https://raw.githubusercontent.com/owner/repo/a5a61c71/claude/policy.json"])
        self.assertEqual(files, {"docs/out.json": b"pinned bytes"})


class FetchRelease(unittest.TestCase):
    RELEASE = (b'{"assets": [{"name": "x.tar.gz", "browser_download_url": "https://dl.example/x.tar.gz", '
               b'"digest": ""}], "html_url": "https://example/r", "published_at": "2026-01-01"}')

    def test_it_waits_for_the_rate_limit_reset_and_goes_on(self):
        calls, slept = [], []
        def opener(req, timeout=None):
            calls.append(req.full_url)
            if len(calls) == 1:
                raise rate_limited(int(time.time()) + 30)
            return Response(self.RELEASE if "api." in req.full_url else b"asset")
        files = run("fetch_release.py", ["o/r", "v1", "x.tar.gz", "d"], opener, slept.append)
        self.assertEqual(len(slept), 1)
        self.assertLessEqual(slept[0], 300)
        self.assertEqual(files["downloads/d/x.tar.gz"], b"asset")

    def test_a_secondary_limit_is_waited_for_by_retry_after(self):
        calls, slept = [], []
        def opener(req, timeout=None):
            calls.append(req.full_url)
            if len(calls) == 1:
                headers = email.message.Message()
                headers["Retry-After"] = "60"
                headers["X-RateLimit-Remaining"] = "4999"
                raise urllib.error.HTTPError(req.full_url, 403, "secondary rate limit", headers, io.BytesIO(b""))
            return Response(self.RELEASE if "api." in req.full_url else b"asset")
        files = run("fetch_release.py", ["o/r", "v1", "x.tar.gz", "d"], opener, slept.append)
        self.assertEqual(slept, [60])
        self.assertIn("downloads/d/x.tar.gz", files)

    def test_a_failed_fetch_leaves_no_directory(self):
        def opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "not found", email.message.Message(), io.BytesIO(b""))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "tools").mkdir()
            (Path(tmp) / "downloads").mkdir()
            shutil.copy(TOOLS / "fetch_release.py", Path(tmp) / "tools" / "fetch_release.py")
            with mock.patch.object(urllib.request, "urlopen", opener), \
                    mock.patch.object(sys, "argv", ["fetch_release.py", "o/r", "v1", "x", "d"]):
                with self.assertRaises(urllib.error.HTTPError):
                    runpy.run_path(str(Path(tmp) / "tools" / "fetch_release.py"), run_name="__main__")
            self.assertFalse((Path(tmp) / "downloads" / "d").exists())

    def test_it_gives_up_after_twenty_minutes(self):
        def opener(req, timeout=None):
            raise rate_limited(int(time.time()) + 3600)
        with self.assertRaises(urllib.error.HTTPError):
            run("fetch_release.py", ["o/r", "v1", "x.tar.gz", "d"], opener)

    def test_the_waits_add_up_to_twenty_minutes_at_most(self):
        slept = []
        def opener(req, timeout=None):
            headers = email.message.Message()
            headers["Retry-After"] = "500"
            raise urllib.error.HTTPError(req.full_url, 429, "too many", headers, io.BytesIO(b""))
        with self.assertRaises(urllib.error.HTTPError):
            run("fetch_release.py", ["o/r", "v1", "x.tar.gz", "d"], opener, slept.append)
        self.assertEqual(slept, [500, 500])   # a third wait would pass 1200 s

    def test_another_error_is_not_waited_for(self):
        slept = []
        def opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "not found", email.message.Message(), io.BytesIO(b""))
        with self.assertRaises(urllib.error.HTTPError):
            run("fetch_release.py", ["o/r", "v1", "x.tar.gz", "d"], opener, slept.append)
        self.assertEqual(slept, [])


if __name__ == "__main__":
    unittest.main()
