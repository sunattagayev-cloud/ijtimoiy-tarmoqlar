"""Dashboard uchun tayyor jadval: data/marts/accounts_latest.csv (1 qator = 1 hisob)."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from .settings import Settings
from .storage import (ACCOUNT_COLUMNS, DAILY_COLUMNS, POST_COLUMNS, load_months, read_table,
                      write_table)

GROWTH_DAYS = (1, 7, 30)
MART_COLUMNS = [
    "account_id", "platform", "sector", "org_name", "also_used_by", "handle", "url", "title",
    "kind", "date", "status", "followers", "followers_change_1d", "followers_change_7d",
    "followers_change_30d", "posts_total", "views_total", "posts_7d", "posts_30d", "last_post_at",
    "avg_views_30d", "avg_likes_30d", "avg_comments_30d", "view_rate_30d_pct",
    "engagement_rate_30d_pct",
]


def _followers_on(daily: pd.DataFrame, day: date) -> pd.Series:
    rows = daily[(daily["date"] == day.isoformat()) & daily["followers"].notna()]
    return rows.set_index("account_id")["followers"]


def build_latest(settings: Settings, day: date) -> pd.DataFrame:
    accounts = read_table(settings.data_dir / "accounts.csv", ACCOUNT_COLUMNS)
    accounts = accounts[accounts["active"] == "yes"].set_index("account_id", drop=False)
    since = day - timedelta(days=max(GROWTH_DAYS) + 1)
    daily = load_months(settings, "account_daily", DAILY_COLUMNS, since)
    daily = daily[daily["date"] <= day.isoformat()]

    # Har hisobning obunachilari ma'lum bo'lgan oxirgi kuni (bir kunlik uzilish bo'shliq bo'lmasin).
    known = daily[daily["followers"].notna()].sort_values("date")
    latest = known.groupby("account_id").tail(1).set_index("account_id")
    last_any = daily.sort_values("date").groupby("account_id").tail(1).set_index("account_id")

    mart = accounts[["account_id", "platform", "sector", "org_name", "also_used_by", "handle",
                     "url", "title", "kind"]].copy()
    mart["status"] = last_any["status"].reindex(mart.index)
    mart["date"] = latest["date"].reindex(mart.index)
    for column in ("followers", "posts_total", "views_total"):
        mart[column] = latest[column].reindex(mart.index).astype("Int64")
    for days in GROWTH_DAYS:
        # Bugungi son bo'lmasa, o'sish hisoblanmaydi: eski sonni bugungidek ko'rsatmaymiz.
        change = _followers_on(daily, day) - _followers_on(daily, day - timedelta(days=days))
        mart[f"followers_change_{days}d"] = change.reindex(mart.index).astype("Int64")

    posts = load_months(settings, "posts", POST_COLUMNS, day - timedelta(days=31))
    posts["day"] = posts["published_at"].str[:10]
    posts = posts[posts["day"] <= day.isoformat()]
    month = posts[posts["day"] > (day - timedelta(days=30)).isoformat()]
    week = posts[posts["day"] > (day - timedelta(days=7)).isoformat()]
    # Postlari o'qiladigan hisoblarda post bo'lmasa 0, o'qilmaydiganlarida bo'sh.
    has_posts = mart["status"].eq("ok") & ~mart["platform"].eq("facebook")
    has_posts |= mart.index.isin(month["account_id"])
    has_posts &= ~mart["kind"].isin(["bot", "group", "user"])
    for column, subset in (("posts_7d", week), ("posts_30d", month)):
        counts = subset.groupby("account_id").size().reindex(mart.index).fillna(0)
        mart[column] = counts.where(has_posts).astype("Int64")
    grouped = month.groupby("account_id")
    mart["last_post_at"] = posts.groupby("account_id")["published_at"].max().reindex(mart.index)
    for metric in ("views", "likes", "comments"):
        mean = grouped[metric].mean().reindex(mart.index)
        mart[f"avg_{metric}_30d"] = mean.astype("Float64").round(1)

    followers = mart["followers"].astype("Float64").where(mart["followers"] > 0)
    interactions = mart[["avg_likes_30d", "avg_comments_30d"]].sum(axis=1, min_count=1)
    mart["view_rate_30d_pct"] = (mart["avg_views_30d"] / followers * 100).round(2)
    mart["engagement_rate_30d_pct"] = (interactions / followers * 100).round(3)
    return mart[MART_COLUMNS].sort_values(["platform", "followers"], ascending=[True, False])


def save_latest(settings: Settings, day: date) -> pd.DataFrame:
    mart = build_latest(settings, day)
    write_table(mart, settings.data_dir / "marts" / "accounts_latest.csv", MART_COLUMNS)
    return mart
