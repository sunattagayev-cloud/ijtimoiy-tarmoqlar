"""Dashboard: data/ jadvallaridan bitta mustaqil HTML fayl yig'adi.

dashboard/index.html shabloniga uslub, skript, shrift va ma'lumot joylanadi. Natija internetga
ulanmasdan ham ochiladi: output/dashboard/index.html
"""

from __future__ import annotations

import base64
import json
import tomllib
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from .accounts import PLATFORMS
from .settings import ROOT, Settings
from .storage import (ACCOUNT_COLUMNS, DAILY_COLUMNS, POST_COLUMNS, RUN_COLUMNS, load_months,
                      read_table)

SOURCE_DIR = ROOT / "dashboard"
POST_DAYS = 90        # dashboardga kiradigan postlar davri
HISTORY_DAYS = 400    # obunachilar tarixi
TOP_PER_ACCOUNT = 8   # matni bilan beriladigan eng yaxshi postlar (har hisobdan)
TOP_OVERALL = 250     # va har platformadan
TEXT_LIMIT = 180

SECTORS = {
    "AJ va MCHJ": "AJ va MChJ",
    "BANKS": "Banklar",
    "INSURANCE": "Sug‘urta",
    "MFO": "Mikromoliya",
    "LOMBARDS": "Lombardlar",
}
ACRONYMS = {"SQB", "KDB", "TBC", "AVO", "MMT", "AJ", "MCHJ", "OTP", "A.O.", "CASH", "TAD"}
SMALL_WORDS = {"va", "and", "for", "nomidagi"}


def display_name(name: str) -> str:
    """'O`ZBEKISTON TEMIR YO`LLARI' -> 'O‘zbekiston Temir Yo‘llari'."""
    def word(token: str) -> str:
        if token in ACRONYMS:
            return {"MCHJ": "MChJ", "CASH": "Cash"}.get(token, token)
        if token.lower() in SMALL_WORDS:
            return token.lower()
        return "-".join(part[:1].upper() + part[1:].lower() for part in token.split("-"))

    text = re.sub(r"(?<=[OGog])[`'’ʻ‘]", "‘", name)
    text = re.sub(r"[`'’ʻ]", "’", text)
    result = " ".join(word(t) for t in text.split())
    return result[:1].upper() + result[1:]


def _numbers(series: pd.Series) -> list[int]:
    """Bo'sh qiymat -1 bo'ladi: JSON ixcham chiqadi, 0 bilan adashmaydi."""
    return pd.to_numeric(series, errors="coerce").fillna(-1).astype("int64").tolist()


def _organisations(accounts: pd.DataFrame, sectors: list[str]) -> list[dict]:
    organisations: dict[str, dict] = {}
    for index, row in enumerate(accounts.to_dict("records")):
        names = [row["org_name"], *(n for n in row["also_used_by"].split("; ") if n)]
        for name in names:
            org = organisations.setdefault(
                name, {"n": display_name(name), "s": sectors.index(row["sector"]), "a": []})
            org["a"].append(index)
    return sorted(organisations.values(), key=lambda o: o["n"])


def _posts(settings: Settings, day: date, index: dict[str, int]) -> tuple[pd.DataFrame, str]:
    first = day - timedelta(days=POST_DAYS - 1)
    posts = load_months(settings, "posts", POST_COLUMNS, first)
    posts["day"] = posts["published_at"].str[:10]
    posts = posts[(posts["day"] >= first.isoformat()) & (posts["day"] <= day.isoformat())
                  & posts["account_id"].isin(list(index))].copy()
    posts = posts.sort_values(["published_at", "post_id"]).reset_index(drop=True)
    base = posts["day"].min() if len(posts) else day.isoformat()
    local = pd.to_datetime(posts["published_at"].str[:16], format="%Y-%m-%dT%H:%M")
    posts["minute"] = ((local - pd.Timestamp(base)).dt.total_seconds() // 60).astype("int64")
    posts["account"] = posts["account_id"].map(index)
    return posts, base


def _top_posts(posts: pd.DataFrame) -> dict[str, list]:
    """Matn va havola faqat ro'yxatlarda ko'rinadigan postlar uchun beriladi."""
    frame = posts[["account_id", "views", "likes"]].astype({"views": "Float64", "likes": "Float64"})
    frame["platform"] = frame["account_id"].str.split(":").str[0]
    chosen: set[int] = set()
    for metric in ("views", "likes"):
        ranked = frame[frame[metric].notna()].sort_values(metric, ascending=False)
        chosen |= set(ranked.groupby("account_id").head(TOP_PER_ACCOUNT).index)
        chosen |= set(ranked.groupby("platform").head(TOP_OVERALL).index)
    rows = sorted(chosen)
    return {
        "i": rows,
        "u": posts.loc[rows, "url"].tolist(),
        "x": [t[:TEXT_LIMIT] for t in posts.loc[rows, "text"]],
    }


def _last_runs(settings: Settings) -> list[dict]:
    """Har platforma bo'yicha oxirgi yig'ish (bo'sh zaxira ishga tushirishlar hisobga olinmaydi)."""
    runs = read_table(settings.data_dir / "runs.csv", RUN_COLUMNS)
    result = []
    for platform in PLATFORMS:
        rows = runs[(runs["platform"] == platform) & (runs["accounts"] != "0")]
        if len(rows):
            row = rows.sort_values("run_id").iloc[-1]
            result.append({k: row[k] for k in ("platform", "state", "finished_at", "message")})
    return result


def collect_data(settings: Settings, day: date, generated: datetime) -> dict:
    accounts = read_table(settings.data_dir / "accounts.csv", ACCOUNT_COLUMNS)
    shown = (accounts["active"] == "yes") & ~accounts["sector"].isin(settings.hidden_sectors)
    accounts = accounts[shown].reset_index(drop=True)
    index = {account: i for i, account in enumerate(accounts["account_id"])}
    sectors = [s for s in SECTORS if s in set(accounts["sector"])]
    sectors += sorted(set(accounts["sector"]) - set(sectors))

    daily = load_months(settings, "account_daily", DAILY_COLUMNS, day - timedelta(days=HISTORY_DAYS))
    daily = daily[(daily["date"] <= day.isoformat()) & daily["account_id"].isin(list(index))]
    days = sorted(daily["date"].unique())
    latest = daily.sort_values("date").groupby("account_id").tail(1).set_index("account_id")
    known = (daily[daily["followers"].notna()].sort_values("date")
             .groupby("account_id").tail(1).set_index("account_id"))
    history = (daily.pivot(index="account_id", columns="date", values="followers")
               .reindex(accounts["account_id"]))

    posts, base = _posts(settings, day, index)
    types = sorted(posts["type"].unique())
    ids = accounts["account_id"]
    return {
        "meta": {
            "generated": generated.isoformat(), "day": day.isoformat(), "base": base,
            "platforms": list(PLATFORMS), "sectors": [SECTORS.get(s, s) for s in sectors],
            "types": types, "runs": _last_runs(settings),
        },
        "accounts": {
            "p": [PLATFORMS.index(p) for p in accounts["platform"]],
            "h": accounts["handle"].tolist(), "t": accounts["title"].tolist(),
            "u": accounts["url"].tolist(), "k": accounts["kind"].tolist(),
            "st": latest["status"].reindex(ids).fillna("").tolist(),
            "m": latest["message"].reindex(ids).fillna("").tolist(),
            "f": _numbers(known["followers"].reindex(ids)),
        },
        "orgs": _organisations(accounts, sectors),
        "days": days,
        "history": [_numbers(row) for _, row in history.iterrows()],
        "posts": {
            "a": posts["account"].astype("int64").tolist(), "t": posts["minute"].tolist(),
            "k": [types.index(t) for t in posts["type"]], "v": _numbers(posts["views"]),
            "l": _numbers(posts["likes"]), "c": _numbers(posts["comments"]),
        },
        "top": _top_posts(posts),
    }


def _font_css(folder: Path) -> str:
    """Shriftlar faylning o'ziga joylanadi, tashqi manzilga murojaat qilinmaydi."""
    ranges = json.loads((folder / "ranges.json").read_text(encoding="utf-8"))
    rules = []
    for name, unicode_range in ranges.items():
        encoded = base64.b64encode((folder / name).read_bytes()).decode()
        rules.append(
            "@font-face{font-family:'Golos Text';font-weight:400 900;font-display:swap;"
            f"src:url(data:font/woff2;base64,{encoded}) format('woff2');"
            f"unicode-range:{unicode_range}}}")
    return "\n".join(rules)


def _inline_svg(path: Path) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(path.read_bytes()).decode()


def build_dashboard(settings: Settings, day: date, generated: datetime,
                    source: Path = SOURCE_DIR) -> Path:
    content = collect_data(settings, day, generated)
    content["meta"]["agency"] = tomllib.loads((source / "agentlik.toml").read_text("utf-8"))
    data = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c")  # post matni sahifa kodiga aralashib ketmasin
    parts = {
        "/*ICON*/": _inline_svg(source / "belgi.svg"),
        "/*LOGO*/": _inline_svg(source / "logo.svg"),
        "/*FONTS*/": _font_css(source / "fonts"),
        "/*STYLE*/": (source / "style.css").read_text(encoding="utf-8"),
        "/*DATA*/": data,
        "/*SCRIPT*/": (source / "app.js").read_text(encoding="utf-8"),
    }
    html = (source / "index.html").read_text(encoding="utf-8")
    for marker, content in parts.items():
        if html.count(marker) != 1:
            raise ValueError(f"Shablonda {marker} bir marta bo'lishi kerak")
        before, after = html.split(marker)
        html = before + content + after
    path = settings.output_dir / "dashboard" / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
