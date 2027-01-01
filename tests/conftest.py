import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from collector.models import Account
from collector.settings import ROOT, Settings
from collector.sources import Context

TZ = ZoneInfo("Asia/Tashkent")


class FakeResponse:
    def __init__(self, body, url="", status=200, headers=None):
        self.headers = headers or {}
        self.status_code = status
        self.url = url
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        return json.loads(self.text)


@pytest.fixture
def settings(tmp_path):
    raw = Settings.load(ROOT / "config" / "settings.toml").raw
    raw["dashboard"] = {}
    for name in ("telegram", "youtube", "instagram", "facebook"):
        raw[name]["request_interval"] = 0
    return Settings(raw=raw, config_dir=tmp_path / "config", data_dir=tmp_path / "data",
                    output_dir=tmp_path / "output")


@pytest.fixture
def context(settings):
    env = {"YOUTUBE_API_KEY": "k", "META_ACCESS_TOKEN": "t", "IG_USER_ID": "1784",
           "FB_ACCESS_TOKEN": "t"}
    return Context(settings=settings, env=env, since=datetime(2026, 12, 2, tzinfo=TZ))


@pytest.fixture
def account():
    def make(platform, handle, kind="", org="Tashkilot", sector="BANKS"):
        return Account(f"{platform}:{handle.lower()}", platform, handle, f"https://x/{handle}",
                       sector, org, "", kind)
    return make


@pytest.fixture
def fake_get(monkeypatch):
    """HttpClient.get o'rniga: route(url, params) -> FakeResponse. So'rovlar calls ga yoziladi."""
    def install(route):
        calls = []

        def get(self, url, params=None, headers=None):
            calls.append(SimpleNamespace(url=url, params=params or {}, headers=headers or {}))
            return route(url, params or {})

        monkeypatch.setattr("collector.http.HttpClient.get", get)
        return calls
    return install
