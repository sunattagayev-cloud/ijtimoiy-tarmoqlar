"""Umumiy ma'lumot tuzilmalari."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

# Hisob holatlari (account_daily.status)
OK = "ok"                # asosiy ko'rsatkichlar olindi
PARTIAL = "partial"      # bir qismi olindi (masalan, obunachilar bor, postlar yopiq)
NO_DATA = "no_data"      # hisob bor, lekin platforma ochiq statistika bermaydi
NOT_FOUND = "not_found"  # havola ishlamaydi yoki hisob o'chirilgan
LOGIN = "login_required"  # sahifa faqat tizimga kirganlarga ko'rinadi
BLOCKED = "blocked"      # sayt so'rovni rad etdi
ERROR = "error"          # texnik xato

# Shu holatdagi hisoblar zaxira ishga tushirishda qayta so'ralmaydi.
FINAL_STATUSES = {OK, PARTIAL, NO_DATA, NOT_FOUND, LOGIN}


@dataclass(frozen=True)
class Account:
    account_id: str          # "telegram:uzumbank"
    platform: str
    handle: str
    url: str
    sector: str
    org_name: str
    also_used_by: str = ""   # shu hisobni ko'rsatgan boshqa tashkilotlar
    kind: str = ""           # channel, bot, group, page, profile


@dataclass
class Post:
    post_id: str
    published_at: datetime
    type: str
    url: str
    text: str = ""
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    reactions: str = ""          # JSON: {"👍": 57, "❤": 26}
    duration_sec: int | None = None
    is_forwarded: bool | None = None


@dataclass
class Result:
    """Bitta hisobning bir kunlik natijasi."""

    account: Account
    status: str
    source: str                              # ma'lumot manbai: t.me, youtube_api ...
    metrics: dict[str, int | None] = field(default_factory=dict)
    posts: list[Post] = field(default_factory=list)
    kind: str = ""
    message: str = ""
    title: str = ""                          # hisobning platformadagi nomi


class PlatformStop(Exception):
    """Platforma bo'yicha yig'ishni to'xtatish kerak (token eskirgan, limit tugagan, blok)."""
