"""Jadval bo'yicha uyg'onganda yig'ish kerakmi va qancha kutish kerak."""

from datetime import date, datetime

import pandas as pd
import pytest

from collector import storage
from collector.__main__ import make_plan
from collector.accounts import load_accounts
from collector.models import OK, Result
from conftest import TZ

NO_KEYS: dict = {}


@pytest.fixture
def listed(settings):
    settings.config_dir.mkdir()
    for name, url in (("telegram", "https://t.me/uzumbank"), ("youtube", "https://youtube.com/@uzum"),
                      ("instagram", "https://instagram.com/uzum"),
                      ("facebook", "https://facebook.com/uzum")):
        pd.DataFrame([{"sector": "BANKS", "name": "UZUM BANK", "urls": url}]).to_excel(
            settings.config_dir / f"{name}_urls.xlsx", index=False)
    return settings


@pytest.mark.parametrize("hour, minute, wait", [(20, 0, 241 * 60), (22, 43, 78 * 60), (23, 59, 120)])
def test_evening_run_waits_until_one_minute_past_midnight(listed, hour, minute, wait):
    plan = make_plan(listed, datetime(2027, 1, 2, hour, minute, tzinfo=TZ), NO_KEYS)
    assert plan["run"] and plan["wait"] == wait


def test_night_run_starts_at_once_when_accounts_are_missing(listed):
    now = datetime(2027, 1, 2, 0, 23, tzinfo=TZ)
    assert make_plan(listed, now, NO_KEYS) == {"run": True, "wait": 0, "missing": 1}
    assert make_plan(listed, now, {"YOUTUBE_API_KEY": "k"})["missing"] == 2


def test_backup_run_stops_when_everything_is_collected(listed):
    now = datetime(2027, 1, 2, 4, 37, tzinfo=TZ)
    account = load_accounts(listed.config_dir, "telegram")[0][0]
    storage.save_results(listed, date(2027, 1, 1), now, [Result(account=account, source="t", status=OK)])
    assert make_plan(listed, now, NO_KEYS) == {"run": False, "wait": 0, "missing": 0}


def test_early_evening_attempt_does_not_hold_a_runner(listed):
    account = load_accounts(listed.config_dir, "telegram")[0][0]
    now = datetime(2027, 1, 2, 18, 43, tzinfo=TZ)
    storage.save_results(listed, date(2027, 1, 1), now, [Result(account=account, source="t", status=OK)])
    assert make_plan(listed, now, NO_KEYS)["run"] is False
