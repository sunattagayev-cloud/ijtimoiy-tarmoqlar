import pandas as pd
import pytest

from collector import accounts
from collector.settings import ROOT
from collector.sources.facebook import parse_public_page
from collector.textutil import clean_text, parse_count, parse_duration, parse_iso_duration, redact


@pytest.mark.parametrize("text, expected", [
    ("93 813 subscribers", 93813), ("93\u00a0813", 93813), ("1.2K", 1200), ("4.43K", 4430),
    ("3,4M", 3_400_000), ("12,345", 12345), ("1.205", 1205), ("45 members", 45), ("0", 0),
    ("12 тыс", 12000), ("1 subscriber", 1), ("no subscribers", None), ("", None), (None, None),
])
def test_parse_count(text, expected):
    assert parse_count(text) == expected


def test_durations_and_text():
    assert parse_duration("0:16") == 16
    assert parse_duration("1:02:03") == 3723
    assert parse_duration("LIVE") is None
    assert parse_iso_duration("PT1H2M3S") == 3723
    assert parse_iso_duration("P0D") == 0
    assert parse_iso_duration(None) is None
    assert clean_text("a\x00 \n b", 3) == "a b"


def test_redact_hides_credentials():
    token, key = "EAA" + "b" * 30, "AIza" + "x" * 35
    message = redact(f"GET /x?access_token={token}&a=1 (kalit {key}, token {token})")
    assert token not in message and key not in message


@pytest.mark.parametrize("parser, url, expected", [
    (accounts.parse_telegram, "https://https://t.me/ehtiromplus001", ("ehtiromplus001", "channel")),
    (accounts.parse_telegram, "https://t.me/paynetuz_official/", ("paynetuz_official", "channel")),
    (accounts.parse_telegram, "https://t.me/s/uzumbank?before=5", ("uzumbank", "channel")),
    (accounts.parse_telegram, "https://t.me/UZEA_Bot", ("UZEA_Bot", "bot")),
    (accounts.parse_telegram, "https://t.me/+AbCd", None),
    (accounts.parse_youtube, "www.youtube.com/@АОГидропроект", ("@АОГидропроект", "channel")),
    (accounts.parse_youtube, "https://youtube.com/channel/UC123", ("UC123", "channel")),
    (accounts.parse_instagram, "https://www.instagram.com/pulmakon.mt?igsh=MWg=", ("pulmakon.mt", "profile")),
    (accounts.parse_instagram, "http://instagram.com/uzgidrouz/", ("uzgidrouz", "profile")),
    (accounts.parse_facebook, "https://www.facebook.com/profile.php?id=100&ti=as", ("100", "page")),
    (accounts.parse_facebook, "https://www.facebook.com/people/MikroMoliya/6156/", ("6156", "page")),
    (accounts.parse_facebook, "https://www.facebook.com/pg/HumansUz/", ("HumansUz", "page")),
    (accounts.parse_facebook, "https://m.facebook.com/ChinobodFayz/?locale2=en_GB", ("ChinobodFayz", "page")),
    (accounts.parse_facebook, "https://www.facebook.com/groups/600", ("600", "group")),
])
def test_url_parsers(parser, url, expected):
    assert parser(url) == expected


def test_load_accounts_merges_shared_and_reports_bad_rows(tmp_path):
    pd.DataFrame({
        "sector": ["A", "A", "B", "B"],
        "name": ["Bir ", "Ikki", "Uch", "To'rt"],
        "URLs": ["https://t.me/kanal", "https://t.me/Kanal/", "https://example.com/x", None],
    }).to_excel(tmp_path / "telegram_urls.xlsx", index=False)
    found, problems = accounts.load_accounts(tmp_path, "telegram")
    assert [(a.account_id, a.org_name, a.also_used_by) for a in found] == [
        ("telegram:kanal", "Bir", "Ikki")]
    assert len(problems) == 3


@pytest.mark.parametrize("platform, rows", [
    ("telegram", 181), ("instagram", 196), ("facebook", 151), ("youtube", 77)])
def test_real_lists_lose_no_row(platform, rows):
    """Ro'yxatdagi har bir qator hisobga aylangan yoki izohda ko'rsatilgan bo'lishi kerak."""
    path = ROOT / "config" / f"{platform}_urls.xlsx"
    if len(pd.read_excel(path)) != rows:
        pytest.skip("ro'yxat o'zgargan")
    found, problems = accounts.load_accounts(ROOT / "config", platform)
    assert len(found) + len(problems) == rows
    assert not [p for p in problems if "tushunarsiz" in p]


def test_facebook_public_page():
    status, metrics, _ = parse_public_page(
        "https://www.facebook.com/uznbu", "NBU | Tashkent | Facebook",
        "NBU, Tashkent. 9,726 likes · 45 talking about this · 30 were here.",
        "NBU\n2026\n9.8K followers • 4 following\nPosts")
    assert status == "ok"
    assert metrics == {"followers": 9800, "following": 4, "page_likes": 9726,
                       "talking_about": 45, "were_here": 30}


def test_facebook_public_page_failures():
    assert parse_public_page("https://www.facebook.com/login/?next=x", "", "", "")[0] == "blocked"
    body = "This content isn't available right now\nWhen this happens..."
    assert parse_public_page("https://www.facebook.com/x", "", "", body)[0] == "not_found"
    assert parse_public_page("https://www.facebook.com/x", "", "", "You must log in to continue")[0] == "blocked"
