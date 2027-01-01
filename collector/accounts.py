"""config/*_urls.xlsx ro'yxatlarini o'qish va havolalarni yagona ko'rinishga keltirish."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pandas as pd

from .models import Account
from .textutil import clean_text

PLATFORMS = ("telegram", "youtube", "instagram", "facebook")


def _split(url: str) -> tuple[str, list[str], dict[str, list[str]]]:
    """Havolani (domen, yo'l qismlari, parametrlar) ga ajratadi; 'https://https://' ni ham tuzatadi."""
    url = re.sub(r"^(?:https?:/*)+", "", url.strip(), flags=re.IGNORECASE)
    parts = urlsplit("https://" + url)
    host = re.sub(r"^(www|m|web)\.", "", parts.netloc.lower())
    path = [unquote(p) for p in parts.path.split("/") if p]
    return host, path, parse_qs(parts.query)


def parse_telegram(url: str) -> tuple[str, str] | None:
    host, path, _ = _split(url)
    if host not in {"t.me", "telegram.me"} or not path:
        return None
    handle = path[1] if path[0] == "s" and len(path) > 1 else path[0]
    if not re.fullmatch(r"\w{4,}", handle, flags=re.ASCII):
        return None
    return handle, "bot" if handle.lower().endswith("bot") else "channel"


def parse_youtube(url: str) -> tuple[str, str] | None:
    host, path, _ = _split(url)
    if host != "youtube.com" or not path:
        return None
    if path[0].startswith("@"):
        return path[0], "channel"
    if path[0] == "channel" and len(path) > 1:
        return path[1], "channel"
    return None


def parse_instagram(url: str) -> tuple[str, str] | None:
    host, path, _ = _split(url)
    if host != "instagram.com" or not path or path[0] in {"p", "reel", "explore", "stories"}:
        return None
    return path[0].lstrip("@"), "profile"


def parse_facebook(url: str) -> tuple[str, str] | None:
    host, path, query = _split(url)
    if host not in {"facebook.com", "fb.com"} or not path:
        return None
    if path[0] == "profile.php":
        return (query["id"][0], "page") if query.get("id") else None
    if path[0] == "groups":
        return (path[1], "group") if len(path) > 1 else None
    if path[0] == "people" and len(path) > 2:
        return path[2], "page"
    if path[0] in {"pg", "pages"} and len(path) > 1:
        return path[-1], "page"
    return path[0], "page"


_PARSERS = {
    "telegram": (parse_telegram, "https://t.me/{}"),
    "youtube": (parse_youtube, "https://www.youtube.com/{}"),
    "instagram": (parse_instagram, "https://www.instagram.com/{}/"),
    "facebook": (parse_facebook, "https://www.facebook.com/{}"),
}


def _canonical_url(platform: str, handle: str, kind: str) -> str:
    if platform == "facebook" and kind == "group":
        return f"https://www.facebook.com/groups/{handle}"
    if platform == "youtube" and not handle.startswith("@"):
        return f"https://www.youtube.com/channel/{handle}"
    return _PARSERS[platform][1].format(handle)


def load_accounts(config_dir: Path, platform: str) -> tuple[list[Account], list[str]]:
    """Ro'yxatni o'qiydi. Qaytaradi: (takrorlanmas hisoblar, e'tibor talab qiladigan qatorlar)."""
    path = config_dir / f"{platform}_urls.xlsx"
    if not path.exists():
        return [], [f"{path.name}: fayl topilmadi"]

    frame = pd.read_excel(path, dtype=str)
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    url_column = next((c for c in ("urls", "url") if c in frame.columns), None)
    if url_column is None or "name" not in frame.columns:
        return [], [f"{path.name}: 'name' va 'urls' ustunlari kerak"]

    parser = _PARSERS[platform][0]
    found: dict[str, Account] = {}
    problems: list[str] = []
    for number, row in enumerate(frame.to_dict("records"), start=2):
        raw_url = clean_text(row[url_column]) if pd.notna(row[url_column]) else ""
        name = clean_text(row["name"]) if pd.notna(row["name"]) else ""
        sector = clean_text(row["sector"]) if pd.notna(row.get("sector")) else ""
        if not raw_url:
            if name:
                problems.append(f"{path.name}, {number}-qator ({name}): havola bo'sh")
            continue
        parsed = parser(raw_url)
        if parsed is None:
            problems.append(f"{path.name}, {number}-qator ({name}): havola tushunarsiz: {raw_url}")
            continue
        handle, kind = parsed
        account_id = f"{platform}:{handle.lower()}"
        if account_id in found:
            first = found[account_id]
            others = "; ".join(x for x in (first.also_used_by, name) if x)
            found[account_id] = Account(**{**first.__dict__, "also_used_by": others})
            problems.append(
                f"{path.name}, {number}-qator ({name}): '{first.org_name}' bilan bir xil hisob"
            )
            continue
        found[account_id] = Account(
            account_id=account_id, platform=platform, handle=handle,
            url=_canonical_url(platform, handle, kind), sector=sector, org_name=name, kind=kind,
        )
    return list(found.values()), problems
