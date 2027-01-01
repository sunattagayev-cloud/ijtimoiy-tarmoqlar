"""CSV jadvallarga yozish va o'qish.

data/accounts.csv                     hisoblar ma'lumotnomasi (1 qator = 1 hisob)
data/account_daily/YYYY-MM.csv        har kun, har hisob: obunachilar va h.k.
data/posts/YYYY-MM.csv                postlar (chop etilgan oyi bo'yicha), oxirgi ko'rsatkichlar bilan
data/post_daily/YYYY-MM/YYYY-MM-DD.csv  har kun, har post: ko'rishlar, like'lar
data/runs.csv                         ishga tushirishlar jurnali

Bir kunda necha marta ishga tushirilmasin, qatorlar takrorlanmaydi.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pandas as pd

from .models import FINAL_STATUSES, Account, Result
from .settings import Settings

ENCODING = "utf-8-sig"  # Excel o'zbekcha va ruscha harflarni to'g'ri ochishi uchun

ACCOUNT_COLUMNS = ["account_id", "platform", "sector", "org_name", "also_used_by", "handle", "url",
                   "title", "kind", "active", "first_seen"]
DAILY_METRICS = ["followers", "following", "posts_total", "views_total", "photos", "videos",
                 "files", "links", "monthly_users", "page_likes", "talking_about", "were_here"]
DAILY_COLUMNS = ["date", "account_id", "status", *DAILY_METRICS, "source", "collected_at",
                 "message"]
POST_METRICS = ["views", "likes", "comments", "shares"]
POST_COLUMNS = ["post_id", "account_id", "published_at", "type", *POST_METRICS, "reactions",
                "duration_sec", "is_forwarded", "url", "text", "first_seen", "updated_at"]
POST_DAILY_COLUMNS = ["date", "post_id", *POST_METRICS]
RUN_COLUMNS = ["run_id", "date", "platform", "started_at", "finished_at", "accounts", "ok",
               "partial", "no_data", "not_found", "blocked", "error", "posts",
               "state", "message"]

INTEGER_COLUMNS = {*DAILY_METRICS, *POST_METRICS, "duration_sec", "accounts", "ok", "partial",
                   "no_data", "not_found", "blocked", "error", "posts"}


def read_table(path: Path, columns: list[str]) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=columns, dtype=object)
    frame = pd.read_csv(path, dtype=str, encoding=ENCODING, keep_default_na=False)
    return frame.reindex(columns=columns, fill_value="").astype(object)


def write_table(frame: pd.DataFrame, path: Path, columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    frame.to_csv(temporary, columns=columns, index=False, encoding=ENCODING, lineterminator="\n")
    temporary.replace(path)


def to_numbers(frame: pd.DataFrame) -> pd.DataFrame:
    """Tahlil uchun: son ustunlarini butun son (Int64) turiga o'tkazadi."""
    frame = frame.copy()
    for column in INTEGER_COLUMNS & set(frame.columns):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
    return frame


def _cell(value: object) -> str:
    return "" if value is None else str(value)


def _upsert(path: Path, columns: list[str], keys: list[str], rows: list[dict], merge,
            sort: list[str]) -> None:
    """rows ni jadvalga qo'shadi; kalit bor bo'lsa merge(eski, yangi) natijasi yoziladi."""
    if not rows:
        return
    table: dict[tuple, dict] = {}
    for row in read_table(path, columns).to_dict("records"):
        table[tuple(row[k] for k in keys)] = row
    for row in rows:
        row = {c: _cell(row.get(c)) for c in columns}
        key = tuple(row[k] for k in keys)
        table[key] = merge(table[key], row) if key in table else row
    frame = pd.DataFrame(table.values(), columns=columns).sort_values(sort, kind="stable")
    write_table(frame, path, columns)


def _prefer_success(old: dict, new: dict) -> dict:
    """Ertalabki muvaffaqiyatli natijani kechki xato bosib ketmasin."""
    if old["status"] in FINAL_STATUSES and new["status"] not in FINAL_STATUSES:
        return old
    return new


def _keep_known(old: dict, new: dict) -> dict:
    """Yangi qiymat bo'sh bo'lsa, eskisi saqlanadi."""
    merged = {column: new[column] or old[column] for column in new}
    if "first_seen" in merged:
        merged["first_seen"] = old["first_seen"] or new["first_seen"]
    return merged


def account_daily_path(settings: Settings, day: date) -> Path:
    return settings.data_dir / "account_daily" / f"{day:%Y-%m}.csv"


def post_daily_path(settings: Settings, day: date) -> Path:
    return settings.data_dir / "post_daily" / f"{day:%Y-%m}" / f"{day:%Y-%m-%d}.csv"


def finished_accounts(settings: Settings, day: date) -> set[str]:
    """Shu kun uchun natijasi bor hisoblar (zaxira ishga tushirish ularni o'tkazib yuboradi)."""
    frame = read_table(account_daily_path(settings, day), DAILY_COLUMNS)
    done = frame[(frame["date"] == day.isoformat()) & frame["status"].isin(FINAL_STATUSES)]
    return set(done["account_id"])


def save_accounts(settings: Settings, platform: str, accounts: list[Account], day: date) -> None:
    """Ma'lumotnomani Excel ro'yxati bilan moslaydi; olib tashlangan hisob active=no bo'ladi."""
    path = settings.data_dir / "accounts.csv"
    table = {row["account_id"]: row for row in read_table(path, ACCOUNT_COLUMNS).to_dict("records")}
    current = {a.account_id for a in accounts}
    for account_id, row in table.items():
        if row["platform"] == platform and account_id not in current:
            row["active"] = "no"
    for account in accounts:
        old = table.get(account.account_id, {})
        table[account.account_id] = {
            **account.__dict__,
            "kind": old.get("kind") or account.kind,
            "title": old.get("title", ""),
            "active": "yes",
            "first_seen": old.get("first_seen") or day.isoformat(),
        }
    frame = pd.DataFrame(table.values(), columns=ACCOUNT_COLUMNS)
    write_table(frame.sort_values(["platform", "sector", "org_name"]), path, ACCOUNT_COLUMNS)


def _save_profiles(settings: Settings, results: list[Result]) -> None:
    """Platformaning o'zidan aniqlangan hisob turi va nomi."""
    path = settings.data_dir / "accounts.csv"
    frame = read_table(path, ACCOUNT_COLUMNS)
    for column in ("kind", "title"):
        known = {r.account.account_id: getattr(r, column) for r in results if getattr(r, column)}
        frame[column] = [known.get(a, old) for a, old in zip(frame["account_id"], frame[column])]
    write_table(frame, path, ACCOUNT_COLUMNS)


def save_results(settings: Settings, day: date, moment: datetime, results: list[Result],
                 lookback_days: int | None = None) -> None:
    stamp = moment.isoformat()
    _upsert(
        account_daily_path(settings, day), DAILY_COLUMNS, ["date", "account_id"],
        [{"date": day.isoformat(), "account_id": r.account.account_id, "status": r.status,
          **r.metrics, "source": r.source, "collected_at": stamp, "message": r.message}
         for r in results],
        _prefer_success, ["date", "account_id"],
    )

    by_month: dict[str, list[dict]] = {}
    snapshots: list[dict] = []
    for result in results:
        for post in result.posts:
            published = post.published_at.astimezone(settings.timezone)
            if published.date() > day:  # yarim tundan keyingi postlar ertangi yig'ishga qoladi
                continue
            row = {
                **post.__dict__,
                "account_id": result.account.account_id,
                "published_at": published.isoformat(),
                "is_forwarded": {True: "yes", False: "no", None: ""}[post.is_forwarded],
                "first_seen": day.isoformat(),
                "updated_at": day.isoformat(),
            }
            by_month.setdefault(f"{published:%Y-%m}", []).append(row)
            if (day - published.date()).days <= settings.lookback_days:
                snapshots.append({"date": day.isoformat(), **row})
    for month, rows in by_month.items():
        _upsert(settings.data_dir / "posts" / f"{month}.csv", POST_COLUMNS, ["post_id"], rows,
                _keep_known, ["published_at", "post_id"])
    _upsert(post_daily_path(settings, day), POST_DAILY_COLUMNS, ["date", "post_id"], snapshots,
            _keep_known, ["post_id"])
    _save_profiles(settings, results)


def append_runs(settings: Settings, rows: list[dict]) -> None:
    _upsert(settings.data_dir / "runs.csv", RUN_COLUMNS, ["run_id", "platform"], rows,
            lambda old, new: new, ["run_id", "platform"])


def load_months(settings: Settings, table: str, columns: list[str], since: date) -> pd.DataFrame:
    """account_daily yoki posts jadvalining kerakli oylarini birlashtirib o'qiydi."""
    files = sorted((settings.data_dir / table).glob("*.csv"))
    frames = [read_table(f, columns) for f in files if f.stem >= f"{since:%Y-%m}"]
    if not frames:
        return to_numbers(pd.DataFrame(columns=columns, dtype=object))
    return to_numbers(pd.concat(frames, ignore_index=True))
