"""Run with python tests/test_scanner.py. No Plex server or network needed."""

import io
import json
import logging
import os
import shutil
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "Scanners", "Series", "TubeArchivist Series Scanner.py")


class Episode(object):
    def __init__(self, *args):
        self.args = args
        self.parts = []


def scanner():
    names = ("Media", "Stack", "Utils", "VideoFiles")
    saved = {name: sys.modules.get(name) for name in names}
    try:
        for name in names:
            sys.modules[name] = types.ModuleType(name)
        sys.modules["Media"].Episode = Episode
        sys.modules["Utils"].SplitPath = lambda path: path.split("/")
        sys.modules["VideoFiles"].CleanName = lambda path: (path, None)
        sys.modules["Stack"].Scan = sys.modules["VideoFiles"].Scan = lambda *a: None
        module = types.ModuleType("test_scanner_plugin")
        with open(SOURCE, "rb") as stream:
            exec(compile(stream.read(), SOURCE, "exec"), module.__dict__)
        return module
    finally:
        for name in names:
            if saved[name] is None:
                del sys.modules[name]
            else:
                sys.modules[name] = saved[name]


class TestScanner(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media)
        self.s = scanner()
        self.s.PLEX_ROOT = self.root
        self.s.Log = logging.getLogger("test")
        self.s.Log.disabled = True
        self.s.setup = self.s.load_ta_config = lambda: None
        self.s.TA_CONFIG = dict(ta_url="https://example.invalid",
                                ta_api_key="fake-secret")
        self.mod = types.ModuleType("ta_plex")
        source = os.path.join(ROOT, "Contents", "Libraries", "Shared", "ta_plex.py")
        with open(source, "rb") as stream:
            exec(compile(stream.read(), source, "exec"), self.mod.__dict__)
        self.s.ta_plex = self.mod
        self.mod.CACHE_SECONDS = 300
        self.mod.time = types.ModuleType("clock")
        self.now = 123456
        self.mod.time.time = lambda: self.now
        self.calls = []
        self.s.read_url = self.read

    def read(self, req):
        path = req.get_full_url().split("/api/")[1]
        self.calls.append(path)
        if path == "ping/":
            return json.dumps(dict(response="pong", version="v0.6.1"))
        item = path.split("/")[1]
        date = "2024-01-02T00:00:00+00:00"
        return json.dumps(dict(youtube_id=item, title=item, vid_type="video",
                               channel=dict(channel_name="Test", channel_id="id"),
                               description="omit-this", vid_thumb_url="/thumb.jpg",
                               published=date, vid_last_refresh=date))

    def scan(self, count=3, folder="channel"):
        self.calls = []
        media = []
        files = [os.path.join(self.media, "%011d.mp4" % i) for i in range(count)]
        for path in files:
            if not os.path.exists(path):
                with open(path, "wb") as f:
                    f.write(b"media")
        self.s.Scan(folder, files, media, [])
        self.assertEqual(len(media), count)
        self.assertEqual(self.calls[0], "ping/")
        return [(item.args, item.parts, item.released_at) for item in media]

    def test_harvest_and_rescan(self):
        for seconds, expected in [(0, [9, 10, 11, 12, 12, 12, 12, 12]),
                                  (300, [9, 2, 2, 2, 1, 1, 1, 1])]:
            self.mod.CACHE_SECONDS = seconds
            results = []
            for size, calls in zip([8, 9, 10, 11, 11, 11, 11, 11], expected):
                results.append(self.scan(size))
                self.assertEqual(len(self.calls), calls)
            if not seconds:
                baseline = results
            else:
                self.assertEqual(results, baseline)

    def test_changed_file_and_stable_neighbor(self):
        baseline = self.scan()
        path = os.path.join(self.media, "00000000001.mp4")
        stamp = os.stat(path).st_mtime
        with open(path, "ab") as stream:
            stream.write(b"added")
        os.utime(path, (stamp, stamp))
        self.assertEqual(self.scan(), baseline)
        self.assertEqual(self.calls, ["ping/", "video/00000000001/"])
        os.utime(path, (stamp, stamp + 5))
        self.scan()
        self.assertEqual(len(self.calls), 2)
        self.scan()
        self.assertEqual(self.calls, ["ping/"])

    def test_legacy_response(self):
        def legacy(req):
            row = json.loads(self.read(req))
            if "version" in row:
                row["version"] = "v0.4.0"
                return json.dumps(row)
            row["published"] = row["vid_last_refresh"] = "2024-01-02"
            return json.dumps(dict(data=row))
        self.s.read_url = legacy
        baseline = self.scan()
        self.assertEqual(self.scan(), baseline)
        self.assertEqual(self.calls, ["ping/"])

    def test_missing_and_unstable_file(self):
        path = os.path.join(self.media, "missing")
        cache = self.mod.ScanCache(self.root, self.s.TA_CONFIG, "test")

        def fetch(item):
            with open(path, "ab") as f:
                f.write(b"x")
            return dict(title=item, season=1, episode="20240101",
                        show="Test", type="video")
        cache.lookup("id", path, fetch)
        cache.lookup("id", path, fetch)
        self.assertFalse(cache.rows)
        self.assertEqual(cache.misses, 2)

    def test_opt_in(self):
        for value in (True, -1, 86401, "300", None):
            self.mod.CACHE_SECONDS = value
            self.scan()
            self.assertEqual(len(self.calls), 4)
        self.s.ta_plex = None
        self.scan()
        self.assertEqual(os.listdir(self.root), [])

    def test_expiry_does_not_slide(self):
        self.scan()
        self.now += 299
        self.scan(4)
        self.assertEqual(len(self.calls), 2)
        self.now += 1
        self.scan(4)
        self.assertEqual(len(self.calls), 4)

    def test_scope_and_contents(self):
        self.scan()
        path = self.mod.ScanCache(self.root, self.s.TA_CONFIG, "channel").file
        with open(path, "rb") as stream:
            payload = stream.read()
        self.assertNotIn(b"fake-secret", payload)
        self.assertNotIn(b"omit-this", payload)
        self.scan(folder="other")
        self.assertEqual(len(self.calls), 4)
        for key in ("ta_url", "ta_api_key"):
            self.s.TA_CONFIG[key] += "2"
            self.scan()
            self.assertEqual(len(self.calls), 4)

    def test_corruption_and_write_failure(self):
        self.scan()
        path = self.mod.ScanCache(self.root, self.s.TA_CONFIG, "channel").file
        for payload in (b"{", b"null", b'{"id":[123455,{}]}'):
            with open(path, "wb") as stream:
                stream.write(payload)
            self.scan()
            self.assertEqual(len(self.calls), 4)
        self.s.PLEX_ROOT = path
        self.scan()
        self.assertEqual(len(self.calls), 4)

    def test_failed_fetch_is_not_cached(self):
        self.s.read_url = lambda req: None if "/video/" in req.get_full_url() else self.read(req)
        self.s.Scan("channel", ["00000000000.mp4"], [], [])
        self.s.read_url = self.read
        self.scan(1)
        self.assertEqual(len(self.calls), 2)


    def request(self, codes, retry="", expected=None):
        m = self.mod
        base = "https://example.invalid"
        req = self.s.Request(base + "/api/video/00000000000/",
                             headers={"Authorization": "Token fake-secret"})
        log, sleeps, calls = [], [], []
        m.time.sleep = sleeps.append
        m.urlopen = lambda *a, **kw: self.fail("Unexpected public request")

        class Local(object):
            def __init__(self, host, port, timeout):
                calls.append((host, port, timeout))

            def request(self, method, path, headers):
                calls.append((method, path, headers["Host"], headers["Authorization"]))

            def getresponse(self):
                self.status = codes.pop(0)
                return self

            def read(self):
                return b"response"

            def getheaders(self):
                return [("retry-after", retry)]

            def close(self):
                pass

        m.HTTPConnection = Local
        m.LOOPBACK_PORT = 8000
        if expected:
            with self.assertRaises(m.HTTPError) as error:
                m.read(req, base, None, log.append)
            self.assertEqual(error.exception.code, expected)
        else:
            self.assertEqual(m.read(req, base, None, log.append), b"response")
        self.assertFalse(codes)
        self.assertEqual(calls[0], ("127.0.0.1", 8000, 10))
        self.assertEqual(calls[1], ("GET", "/api/video/00000000000/",
                                    "example.invalid", "Token fake-secret"))
        for private in ("fake-secret", "example.invalid", "00000000000"):
            self.assertNotIn(private, " ".join(log))
        return log, sleeps

    def test_transport_defaults(self):
        m = self.mod
        self.assertEqual((m.LOOPBACK_PORT, m.RETRIES, m.LOG_REQUESTS), (0, 0, False))
        self.assertEqual(self.request([503], expected=503), ([], []))

    def test_retry_after_and_logging(self):
        self.mod.RETRIES = 2
        self.mod.LOG_REQUESTS = True
        log, sleeps = self.request([429, 503, 200], "3")
        self.assertEqual(len(log), 3)
        self.assertEqual(sleeps, [3, 3])
        self.assertIn("status=429", log[0])
        self.assertEqual(self.request([429], "60", 429)[1], [])
        self.assertEqual(len(self.request([503, 503, 503], expected=503)[1]), 2)

    def test_no_redirect_or_permanent_retry(self):
        self.mod.RETRIES = 2
        for code in [301, 302, 400, 401, 403, 404]:
            self.assertEqual(self.request([code], expected=code), ([], []))

    def test_url_and_port(self):
        req = self.s.Request("https://example.invalid/one")
        self.mod.LOOPBACK_PORT = 8000
        with self.assertRaises(ValueError):
            self.mod.local_get(req, "https://other.invalid")
        for port in (-1, True, 65536, "80"):
            self.mod.LOOPBACK_PORT = port
            with self.assertRaises(ValueError):
                self.mod.local_get(req, "https://example.invalid")

    def test_normal_route(self):
        req = self.s.Request("https://example.invalid/one")
        options = []
        def fetch(request, **kwargs):
            options.append(kwargs)
            return io.BytesIO(b"test")
        self.mod.urlopen = fetch
        self.assertEqual(self.mod.read(req, "", None, None), b"test")
        self.assertEqual(options, [{"context": None}])


    def test_timeout_and_date(self):
        m = self.mod
        m.RETRIES = 1
        self.assertEqual(self.request([429, 200], "Fri, 02 Jan 1970 10:17:40 GMT")[1], [4])
        seen = []
        m.LOOPBACK_PORT = 0
        def get(request, **kw):
            seen.append(kw["timeout"])
            if len(seen) == 1:
                raise m.socket.timeout()
            return io.BytesIO(b"ok")
        m.urlopen = get
        m.time.sleep = lambda delay: None
        req = self.s.Request("https://example.invalid/api/ping/")
        self.assertEqual(m.read(req, "", None, None), b"ok")
        self.assertEqual(seen, [10, 10])

    def test_version_and_route(self):
        self.scan()
        self.s.test_ta_connection = lambda: (True, [0, 6, 2])
        for port in (0, 8000):
            self.mod.LOOPBACK_PORT = port
            self.calls = []
            media = []
            self.s.Scan("channel", ["00000000000.mp4"], media, [])
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(len(media), 1)


if __name__ == "__main__":
    unittest.main()
