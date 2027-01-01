"""HTTP so'rovlar: tezlikni cheklash va vaqtinchalik xatolarda qayta urinish."""

from __future__ import annotations

import threading
import time

import requests

USER_AGENT = "ijtimoiy-tarmoqlar/1.0 (+https://github.com/sunattagayev-cloud/ijtimoiy-tarmoqlar)"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class HttpClient:
    """Bir nechta oqimdan xavfsiz foydalaniladigan, so'rovlar orasida kutadigan mijoz."""

    def __init__(self, interval: float, timeout: float = 30, retries: int = 3):
        self._interval = interval
        self._timeout = timeout
        self._retries = retries
        self._lock = threading.Lock()
        self._next_at = 0.0
        self._local = threading.local()

    def _session(self) -> requests.Session:
        if not hasattr(self._local, "session"):
            session = requests.Session()
            session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en"})
            self._local.session = session
        return self._local.session

    def _wait_turn(self) -> None:
        with self._lock:
            delay = self._next_at - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self._next_at = time.monotonic() + self._interval

    def _pause_all(self, seconds: float) -> None:
        with self._lock:
            self._next_at = max(self._next_at, time.monotonic() + seconds)

    def get(self, url: str, **kwargs) -> requests.Response:
        for attempt in range(self._retries + 1):
            self._wait_turn()
            try:
                response = self._session().get(url, timeout=self._timeout, **kwargs)
            except (requests.ConnectionError, requests.Timeout):
                if attempt == self._retries:
                    raise
                time.sleep(2 ** attempt)
                continue
            if response.status_code not in RETRY_STATUSES or attempt == self._retries:
                return response
            retry_after = response.headers.get("Retry-After", "")
            pause = float(retry_after) if retry_after.isdigit() else 2.0 ** (attempt + 1)
            self._pause_all(min(pause, 120))
        raise AssertionError("unreachable")
