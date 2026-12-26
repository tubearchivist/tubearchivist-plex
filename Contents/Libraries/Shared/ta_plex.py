"""Optional request settings for both the Plex scanner and metadata agent."""

LOG_REQUESTS = False       # True for timing, status, retries and cache totals
LOOPBACK_PORT = 0          # 0 uses the configured URL, otherwise HTTP on 127.0.0.1
RETRIES = 0                # 0-2 extra GET attempts for transient failures
TIMEOUT = 10               # seconds per socket operation when loopback/retries enabled
CACHE_SECONDS = 0          # 0 disables change detection, max 86400

import hashlib
import io
import json
import os
import random
import socket
import tempfile
import time
from email.utils import mktime_tz, parsedate_tz

try:
    from http.client import HTTPConnection, HTTPException
    from urllib.error import HTTPError, URLError
    from urllib.parse import urlsplit
    from urllib.request import urlopen
except ImportError:
    from httplib import HTTPConnection, HTTPException
    from urllib2 import HTTPError, URLError, urlopen
    from urlparse import urlsplit


def local_get(request, base):
    """Connect directly. Never forward credentials to a redirect or proxy."""
    url = request.get_full_url()
    if not url.startswith(base.rstrip("/") + "/") or request.get_method() != "GET":
        raise ValueError("Unexpected request for local connection")
    if type(LOOPBACK_PORT) is not int or not 1 <= LOOPBACK_PORT <= 65535:
        raise ValueError("Invalid LOOPBACK_PORT")
    target = urlsplit(url)
    if target.username or target.password or target.path.startswith("//"):
        raise ValueError("Unexpected local target")
    headers = {"Host": target.netloc,
               "Authorization": request.get_header("Authorization")}
    path = target.path + ("?" + target.query if target.query else "")
    conn = HTTPConnection("127.0.0.1", LOOPBACK_PORT, timeout=TIMEOUT)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise HTTPError(url, response.status, "Request failed",
                            dict(response.getheaders()), io.BytesIO())
        return response.read()
    finally:
        conn.close()


def retry_delay(error, attempt):
    if isinstance(error, HTTPError):
        if error.code not in (408, 429, 500, 502, 503, 504):
            return None
        raw = getattr(error, "hdrs", None) or getattr(error, "headers", None)
        headers = dict((k.lower(), v) for k, v in (raw or {}).items())
        value = headers.get("retry-after", "").strip()
        if value:
            if value.isdigit():
                return int(value) if len(value) < 10 else None
            try:
                date = parsedate_tz(value)
                if date:
                    return max(0, mktime_tz(date) - time.time())
            except (ValueError, OverflowError, OSError):
                return None
    return 2 ** attempt + random.random()


def read(request, base, context, log):
    """Retry idempotent requests only. Never log URLs or credentials."""
    if (LOOPBACK_PORT or RETRIES) and (type(TIMEOUT) is not int or not 1 <= TIMEOUT <= 60):
        raise ValueError("Invalid TIMEOUT")
    retries = RETRIES if type(RETRIES) is int and 0 <= RETRIES <= 2 else 0
    options = {"context": context}
    if retries:
        options["timeout"] = TIMEOUT
    for attempt in range(retries + 1):
        start = time.time()
        status = "transport error"
        delay = None
        try:
            if LOOPBACK_PORT:
                body = local_get(request, base)
            else:
                response = urlopen(request, **options)
                try:
                    body = response.read()
                finally:
                    response.close()
            status = 200
            return body
        except (HTTPError, URLError, socket.error, HTTPException) as err:
            status = getattr(err, "code", "transport error")
            if attempt == retries or request.get_method() != "GET":
                raise
            delay = retry_delay(err, attempt)
            if delay is None or delay > 30:
                delay = None
                raise
            if isinstance(err, HTTPError):
                err.close()
        finally:
            if LOG_REQUESTS is True:
                path = urlsplit(request.get_full_url()).path
                kind = next((k for k in ("video", "channel", "ping", "media")
                             if "/" + k + "/" in path), "other")
                log("TA GET %s via %s attempt=%d status=%s ms=%d retry_s=%s" % (
                    kind,
                    "loopback" if LOOPBACK_PORT else "configured URL",
                    attempt + 1, status, (time.time() - start) * 1000,
                    "-" if delay is None else "%.2f" % delay))
        time.sleep(delay)


def signature(path):
    """Do not read media contents. Python 2 lacks st_mtime_ns."""
    try:
        st = os.stat(path)
        return [st.st_size, getattr(st, "st_mtime_ns", st.st_mtime),
                st.st_ctime, st.st_ino]
    except (OSError, TypeError, ValueError, OverflowError):
        return None


class ScanCache(object):
    """One file per server and folder. Discard unknown formats."""

    limit = 4 * 1024 * 1024
    fields = ("show", "type", "title", "season", "episode")
    role = "Scanner"

    def __init__(self, root, config, path):
        self.rows = {}
        self.hits = self.misses = self.changed = self.expired = 0
        self.enabled = type(CACHE_SECONDS) is int and 0 < CACHE_SECONDS <= 86400
        if not self.enabled:
            return
        scope = ["v2", self.role, config.get("ta_url"), config.get("ta_api_key"),
                 config.get("version"), LOOPBACK_PORT, path]
        try:
            key = hashlib.sha256(json.dumps(scope).encode("utf-8")).hexdigest()
        except (ValueError, TypeError):
            self.enabled = False
            return
        self.folder = os.path.join(root, "Cache", "TubeArchivist Scanner")
        self.file = os.path.join(self.folder, key + ".json")
        try:
            with open(self.file, "rb") as stream:
                rows = json.loads(stream.read(self.limit + 1))
            now = time.time()
            for item, row in rows.items():
                stamp, sig, data = row
                if (isinstance(sig, list) and self.valid(data)
                        and 0 <= now - stamp < CACHE_SECONDS):
                    self.rows[item] = row
                else:
                    self.expired += 1
        except (IOError, OSError, ValueError, TypeError, AttributeError,
                KeyError, RuntimeError, OverflowError):
            self.rows = {}

    def valid(self, data):
        return (isinstance(data, dict) and isinstance(data["season"], int)
                and all(isinstance(data[k], (str, type(u"")))
                        for k in ("show", "title", "type", "episode"))
                and len(data["episode"]) == 8 and data["episode"].isdigit())

    def current(self, item, sig):
        row = self.rows.get(item)
        if row:
            stamp, old, data = row
            if sig is None or sig != old:
                self.changed += 1
            elif 0 <= time.time() - stamp < CACHE_SECONDS:
                return data
            else:
                self.expired += 1
            del self.rows[item]
        return None

    def lookup(self, item, path, fetch):
        if not self.enabled:
            return fetch(item)
        sig = signature(path)
        data = self.current(item, sig)
        if data is not None:
            self.hits += 1
            return data
        self.misses += 1
        data = fetch(item)
        if data and sig is not None and signature(path) == sig:
            self.rows[item] = [time.time(), sig, {k: data[k] for k in self.fields}]
        return data

    def save(self, log):
        if not self.enabled:
            return
        if LOG_REQUESTS is True:
            log("%s cache: %d hits, %d lookups, %d changed, %d expired" %
                (self.role, self.hits, self.misses, self.changed, self.expired))
        if not self.misses and not self.expired:
            return
        tmp = None
        try:
            payload = json.dumps(self.rows).encode("utf-8")
            if len(payload) > self.limit:
                return
            if not os.path.isdir(self.folder):
                os.makedirs(self.folder, 0o700)
            with tempfile.NamedTemporaryFile(dir=self.folder, delete=False) as f:
                tmp = f.name
                f.write(payload)
            if (os.name == "nt" and not hasattr(os, "replace")
                    and os.path.exists(self.file)):
                os.remove(self.file)
            getattr(os, "replace", os.rename)(tmp, self.file)
        except (IOError, OSError, ValueError, TypeError):
            log("Could not save episode cache. Continuing without it.")
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
