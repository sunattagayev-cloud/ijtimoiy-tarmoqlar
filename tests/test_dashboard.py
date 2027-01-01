import json
import re
from dataclasses import replace
from datetime import date, datetime

import pytest

from collector import storage
from collector.dashboard import build_dashboard, collect_data, display_name
from collector.models import Post, Result
from conftest import TZ

DAY = date(2026, 12, 31)
NOW = datetime(2027, 1, 1, 0, 1, tzinfo=TZ)


@pytest.mark.parametrize("raw, shown", [
    ("O`ZBEKISTON TEMIR YO`LLARI", "O‘zbekiston Temir Yo‘llari"),
    ("OLMALIQ KON-METALLURGIYA KOMBINATI", "Olmaliq Kon-Metallurgiya Kombinati"),
    ("TA`MINOTCHI-PAXTA", "Ta’minotchi-Paxta"),
    ("SQB INSURANCE SUG`URTA KOMPANIYASI", "SQB Insurance Sug‘urta Kompaniyasi"),
])
def test_display_name(raw, shown):
    assert display_name(raw) == shown


@pytest.fixture
def filled(settings, account):
    shared = replace(account("telegram", "k", org="BIR", sector="BANKS"), also_used_by="IKKI")
    video = account("youtube", "@v", org="BIR", sector="BANKS")
    nasty = Post("telegram:k/1", datetime(2026, 12, 30, 18, 5, tzinfo=TZ), "text", "https://t.me/k/1",
                 "</script><script>alert(1)</script>", views=10, likes=None)
    storage.save_accounts(settings, "telegram", [shared], DAY)
    storage.save_accounts(settings, "youtube", [video], DAY)
    storage.save_results(settings, DAY, NOW, [
        Result(shared, "ok", "t.me", {"followers": 100}, [nasty], "channel")])
    return settings


def test_data_keeps_unknown_apart_from_zero_and_shares_accounts(filled):
    data = collect_data(filled, DAY, NOW)
    assert data["accounts"]["f"] == [100, -1]
    assert data["accounts"]["st"] == ["ok", ""]
    assert data["posts"]["l"] == [-1]
    assert {o["n"]: o["a"] for o in data["orgs"]} == {"Bir": [0, 1], "Ikki": [0]}
    assert data["meta"]["base"] == "2026-12-30" and data["posts"]["t"] == [18 * 60 + 5]


def test_hidden_sector_is_collected_but_not_shown(filled):
    filled.raw["dashboard"] = {"hidden_sectors": ["BANKS"]}
    data = collect_data(filled, DAY, NOW)
    assert data["orgs"] == [] and data["posts"]["a"] == [] and data["meta"]["sectors"] == []


def test_page_is_self_contained_and_post_text_cannot_break_out(filled):
    html = build_dashboard(filled, DAY, NOW).read_text(encoding="utf-8")
    assert "<script>alert(1)" not in html
    assert not re.search(r"/\*(ICON|LOGO|FONTS|STYLE|DATA|SCRIPT)\*/", html)
    assert not re.search(r'(src|href)="(https?:)?//', html)
    embedded = re.search(r'id="data">(.*?)</script>', html, flags=re.S).group(1)
    assert json.loads(embedded)["top"]["x"] == ["</script><script>alert(1)</script>"]


def test_agency_logo_links_and_slogans_reach_the_page(filled):
    html = build_dashboard(filled, DAY, NOW).read_text(encoding="utf-8")
    agency = json.loads(re.search(r'id="data">(.*?)</script>', html, flags=re.S).group(1))["meta"]["agency"]
    assert agency["nom"] == "Standard and Sensitive Ratings"
    assert agency["sayt"].startswith("https://") and agency["telegram"].startswith("https://t.me/")
    assert html.count("data:image/svg+xml;base64,") == 2  # logotip va brauzer belgisi
    slogans = agency["sloganlar"]
    assert len(slogans) == len(set(slogans)) >= 2 and max(map(len, slogans)) <= 60
