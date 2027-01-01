"""Meta Graph API uchun umumiy mijoz (Instagram va Facebook)."""

from __future__ import annotations

import json
import time

from ..http import HttpClient
from ..models import PlatformStop
from ..textutil import redact

# 190, 102: token eskirgan. 4, 17, 32, 613 va 800xx: so'rovlar limiti tugagan.
TOKEN_CODES = {102, 190}
LIMIT_CODES = {4, 17, 32, 613}
PERMISSION_CODES = {10, 200}

# Meta bir soatlik sarfni foizda qaytaradi (so'rovlar soni va ularning og'irligi). Shu foizdan
# oshsa, sarf kamayguncha kutamiz. Jami kutish MAX_WAIT dan oshsa, qolgani zaxira yig'ishga qoladi.
USAGE_LIMIT = 75
PAUSE = 300
MAX_WAIT = 3 * 3600


def app_usage(headers) -> int:
    try:
        return int(max(json.loads(headers.get("x-app-usage", "{}")).values(), default=0))
    except (ValueError, TypeError, AttributeError):
        return 0


class GraphError(Exception):
    def __init__(self, code: int, subcode: int, message: str):
        super().__init__(message)
        self.code, self.subcode = code, subcode


class GraphApi:
    def __init__(self, token: str, version: str, interval: float):
        self._client = HttpClient(interval)
        self._base = f"https://graph.facebook.com/{version}"
        self._headers = {"Authorization": f"Bearer {token}"}  # token havolada emas
        self._waited = 0

    def _wait(self, reason: str) -> bool:
        if self._waited + PAUSE > MAX_WAIT:
            return False
        print(f"   Meta chegarasi: {reason}, {PAUSE // 60} daqiqa kutilmoqda", flush=True)
        time.sleep(PAUSE)
        self._waited += PAUSE
        return True

    def call(self, path: str, **params) -> dict:
        response = self._client.get(f"{self._base}/{path}", params=params, headers=self._headers)
        usage = app_usage(response.headers)
        try:
            payload = response.json()
        except ValueError:
            raise RuntimeError(f"Graph API: HTTP {response.status_code}") from None
        error = payload.get("error")
        if not error:
            if usage >= USAGE_LIMIT:
                self._wait(f"soatlik sarf {usage}%")
            return payload
        code, subcode = int(error.get("code", 0)), int(error.get("error_subcode", 0))
        message = redact(error.get("message", "noma'lum xato"))
        if code in TOKEN_CODES:
            raise PlatformStop(f"Token yaroqsiz yoki muddati tugagan: {message}")
        if code in LIMIT_CODES or 80000 <= code < 80100:
            if self._wait("soatlik sarf tugadi"):
                return self.call(path, **params)
            raise PlatformStop(f"So'rovlar limiti tugadi: {message}")
        if code in PERMISSION_CODES:
            raise PlatformStop(f"Ruxsat yetarli emas: {message}")
        raise GraphError(code, subcode, message)
