from datetime import date, datetime

import openpyxl
import pandas as pd
import pytest

from collector import __main__ as cli
from collector import storage
from collector.marts import build_latest
from collector.models import PlatformStop, Post, Result
from collector.report import build_report
from conftest import TZ

DAY1, DAY2 = date(2026, 12, 30), date(2026, 12, 31)
NOW = datetime(2026, 12, 31, 21, 37, tzinfo=TZ)


def make_post(views=100, likes=5, when=datetime(2026, 12, 29, 20, 0, tzinfo=TZ), text="Salom"):
    return Post("telegram:k/1", when, "text", "https://t.me/k/1", text, views=views, likes=likes)


def save(settings, account, day, followers, status="ok", posts=()):
    storage.save_accounts(settings, "telegram", [account], day)
    storage.save_results(settings, day, NOW, [
        Result(account, status, "t.me", {"followers": followers}, list(posts), "channel")])


def daily(settings):
    return storage.load_months(settings, "account_daily", storage.DAILY_COLUMNS, DAY1)


def test_rerun_same_day_updates_instead_of_duplicating(settings, account):
    a = account("telegram", "k")
    save(settings, a, DAY2, 100, posts=[make_post(100)])
    save(settings, a, DAY2, 101, posts=[make_post(150)])
    assert daily(settings)["followers"].tolist() == [101]
    posts = storage.load_months(settings, "posts", storage.POST_COLUMNS, DAY1)
    assert posts["views"].tolist() == [150]
    snapshot = pd.read_csv(storage.post_daily_path(settings, DAY2), encoding="utf-8-sig")
    assert snapshot["views"].tolist() == [150]


def test_error_does_not_erase_success_and_unknown_is_not_zero(settings, account):
    a = account("telegram", "k")
    save(settings, a, DAY2, 100)
    save(settings, a, DAY2, None, status="error")
    row = daily(settings).iloc[0]
    assert (row["status"], row["followers"]) == ("ok", 100)
    assert pd.isna(row["views_total"])


def test_post_history_and_first_seen(settings, account):
    a = account("telegram", "k")
    save(settings, a, DAY1, 100, posts=[make_post(100)])
    save(settings, a, DAY2, 100, posts=[make_post(180, likes=None)])
    row = storage.load_months(settings, "posts", storage.POST_COLUMNS, DAY1).iloc[0]
    assert (row["views"], row["likes"]) == (180, 5)
    assert (row["first_seen"], row["updated_at"]) == ("2026-12-30", "2026-12-31")
    history = [pd.read_csv(storage.post_daily_path(settings, d), encoding="utf-8-sig")["views"][0]
               for d in (DAY1, DAY2)]
    assert history == [100, 180]


def test_removed_account_becomes_inactive(settings, account):
    save(settings, account("telegram", "eski"), DAY1, 1)
    storage.save_accounts(settings, "telegram", [account("telegram", "yangi")], DAY2)
    table = storage.read_table(settings.data_dir / "accounts.csv", storage.ACCOUNT_COLUMNS)
    assert dict(zip(table["account_id"], table["active"])) == {
        "telegram:eski": "no", "telegram:yangi": "yes"}


def test_latest_mart(settings, account):
    a = account("telegram", "k")
    save(settings, a, DAY1, 100)
    save(settings, a, DAY2, 110, posts=[
        make_post(50, 4), Post("telegram:k/2", datetime(2026, 12, 5, 9, tzinfo=TZ), "photo", "u",
                               views=60, likes=6, comments=1)])
    row = build_latest(settings, DAY2).iloc[0]
    assert row["followers_change_1d"] == 10 and pd.isna(row["followers_change_7d"])
    assert (row["posts_7d"], row["posts_30d"]) == (1, 2)
    assert row["avg_views_30d"] == 55 and row["view_rate_30d_pct"] == 50
    assert row["engagement_rate_30d_pct"] == pytest.approx((5 + 1) / 110 * 100, abs=0.001)


def test_mart_does_not_invent_growth_when_today_is_missing(settings, account):
    a = account("telegram", "k")
    save(settings, a, DAY1, 100)
    save(settings, a, DAY2, None, status="error")
    row = build_latest(settings, DAY2).iloc[0]
    assert (row["followers"], row["date"], row["status"]) == (100, "2026-12-30", "error")
    assert pd.isna(row["followers_change_1d"])


def test_report_keeps_formula_like_text_as_text(settings, account):
    save(settings, account("telegram", "k"), DAY2, 100, posts=[make_post(text="=1+1")])
    book = openpyxl.load_workbook(build_report(settings, DAY2))
    assert book.sheetnames == ["Hisoblar", "Kunlik", "Postlar_30_kun"]
    sheet = book["Postlar_30_kun"]
    column = [c.value for c in sheet[1]].index("text")
    assert sheet[2][column].value == "=1+1" and sheet[2][column].data_type == "s"


def test_snapshot_is_always_the_previous_day(settings):
    assert settings.snapshot_date(datetime(2027, 1, 1, 0, 1, tzinfo=TZ)) == DAY2
    assert settings.snapshot_date(datetime(2027, 1, 1, 15, 0, tzinfo=TZ)) == DAY2


def test_posts_after_midnight_wait_for_the_next_day(settings, account):
    late = make_post(when=datetime(2027, 1, 1, 0, 0, 30, tzinfo=TZ))
    save(settings, account("telegram", "k"), DAY2, 100, posts=[late])
    assert storage.load_months(settings, "posts", storage.POST_COLUMNS, DAY1).empty


def write_list(settings, platform, urls):
    settings.config_dir.mkdir(exist_ok=True)
    pd.DataFrame({"sector": "S", "name": [f"T{i}" for i in range(len(urls))], "urls": urls}
                 ).to_excel(settings.config_dir / f"{platform}_urls.xlsx", index=False)


@pytest.fixture
def run_cli(settings, monkeypatch):
    monkeypatch.setattr(cli.Settings, "load", classmethod(lambda cls: settings))
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    return lambda *args: cli.main(["collect", *args])


def test_cli_partial_stop_is_saved_then_only_missing_finishes(settings, monkeypatch, run_cli):
    write_list(settings, "telegram", ["https://t.me/birinchi", "https://t.me/ikkinchi"])
    seen = []

    def stops_halfway(accounts, context):
        seen.append([a.handle for a in accounts])
        yield Result(accounts[0], "ok", "t.me", {"followers": 1}, kind="channel")
        if len(accounts) > 1:
            raise PlatformStop("limit access_token=sir")

    monkeypatch.setattr(cli.SOURCES["telegram"], "collect", stops_halfway)
    assert run_cli("--platforms", "telegram") == 1
    assert run_cli("--platforms", "telegram", "--only-missing") == 0
    assert seen == [["birinchi", "ikkinchi"], ["ikkinchi"]]
    runs = storage.read_table(settings.data_dir / "runs.csv", storage.RUN_COLUMNS)
    assert "sir" not in " ".join(runs["message"])


def test_cli_without_key_is_skipped_not_failed(settings, run_cli):
    write_list(settings, "youtube", ["www.youtube.com/@a"])
    assert run_cli("--platforms", "youtube") == 0
    runs = storage.read_table(settings.data_dir / "runs.csv", storage.RUN_COLUMNS)
    assert runs["state"].tolist() == ["skipped"]
