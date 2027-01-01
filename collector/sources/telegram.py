"""Telegram: hammaga ochiq t.me sahifalaridan kanal va post ko'rsatkichlari.

t.me/<kanal>    obunachilarning aniq soni
t.me/s/<kanal>  rasm/video/fayl/havola soni va postlar (ko'rishlar, reaksiyalar)
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Iterator

from bs4 import BeautifulSoup, Tag

from ..http import HttpClient
from ..models import BLOCKED, ERROR, NO_DATA, NOT_FOUND, OK, PARTIAL, Account, Post, Result
from ..textutil import clean_text, parse_count, parse_duration, redact

SOURCE = "t.me"
COUNTERS = {"photo": "photos", "video": "videos", "file": "files", "link": "links"}

# Tartib muhim: birinchi mos kelgani post turi bo'ladi.
POST_TYPES = (
    ("album", ".tgme_widget_message_grouped_wrap"),
    ("poll", ".tgme_widget_message_poll"),
    ("video_note", ".tgme_widget_message_roundvideo, .tgme_widget_message_roundvideo_player"),
    ("video", ".tgme_widget_message_video_player, .tgme_widget_message_video_wrap"),
    ("photo", ".tgme_widget_message_photo_wrap"),
    ("audio", ".tgme_widget_message_voice_player, .tgme_widget_message_voice, .audio"),
    ("document", ".tgme_widget_message_document_wrap, .tgme_widget_message_document"),
    ("sticker", ".tgme_widget_message_sticker_wrap"),
)


def configured(settings, env) -> str | None:
    return None


def parse_landing(html: str) -> dict:
    """t.me/<kanal> sahifasi: hisob turi va obunachilar."""
    soup = BeautifulSoup(html, "lxml")
    if soup.select_one(".tgme_page_title") is None:
        return {"kind": "", "found": False}
    extra = soup.select_one(".tgme_page_extra")
    extra_text = clean_text(extra.get_text(" ")) if extra else ""
    action = soup.select_one(".tgme_page_action")
    action_text = clean_text(action.get_text(" ")).lower() if action else ""
    lowered = extra_text.lower()

    info: dict = {"found": True, "kind": "user", "followers": None, "monthly_users": None}
    if "subscriber" in lowered:
        info.update(kind="channel", followers=parse_count(extra_text))
    elif "member" in lowered:
        info.update(kind="group", followers=parse_count(extra_text.split(",")[0]))
    elif "start bot" in action_text or "user" in lowered:
        info["kind"] = "bot"
        if "user" in lowered and not lowered.startswith("@"):
            info["monthly_users"] = parse_count(extra_text)
    return info


def parse_counters(soup: BeautifulSoup) -> dict[str, int | None]:
    values: dict[str, int | None] = {}
    for counter in soup.select(".tgme_channel_info_counter"):
        value = counter.select_one(".counter_value")
        label = counter.select_one(".counter_type")
        if value is None or label is None:
            continue
        for key, column in COUNTERS.items():
            if label.get_text(strip=True).lower().startswith(key):
                values[column] = parse_count(value.get_text())
    # Sahifa yopiq bo'lmasa, ko'rsatilmagan hisoblagich nolga teng.
    return {column: values.get(column, 0) for column in COUNTERS.values()} if values else {}


def _reactions(message: Tag) -> dict[str, int]:
    reactions: dict[str, int] = {}
    for node in message.select(".tgme_widget_message_reactions .tgme_reaction"):
        emoji_node = node.select_one("b")
        emoji = clean_text(emoji_node.get_text()) if emoji_node else ""
        text = clean_text(node.get_text(" "))
        count = parse_count(text.replace(emoji, "", 1) if emoji else text)
        if count is None:
            continue
        if any("paid" in c for c in node.get("class", [])):
            emoji = "paid_stars"
        reactions[emoji or "custom"] = reactions.get(emoji or "custom", 0) + count
    return reactions


def parse_messages(soup: BeautifulSoup, text_limit: int) -> list[Post]:
    posts: list[Post] = []
    for message in soup.select(".tgme_widget_message[data-post]"):
        if "service_message" in message.get("class", []):
            continue
        time_node = message.select_one(".tgme_widget_message_date time[datetime]")
        if time_node is None:
            continue
        native_id = message["data-post"]
        views = message.select_one(".tgme_widget_message_views")
        text = message.select_one(".tgme_widget_message_text.js-message_text")
        duration = message.select_one(".message_video_duration, .tgme_widget_message_voice_duration")
        kind = next((name for name, css in POST_TYPES if message.select_one(css)), None)
        if kind is None:
            kind = "text" if text else "other"
        reactions = _reactions(message)
        posts.append(Post(
            post_id=f"telegram:{native_id.lower()}",
            published_at=datetime.fromisoformat(time_node["datetime"]),
            type=kind,
            url=f"https://t.me/{native_id}",
            text=clean_text(text.get_text(" "), text_limit) if text else "",
            views=parse_count(views.get_text()) if views else None,
            likes=sum(v for k, v in reactions.items() if k != "paid_stars") if reactions else None,
            reactions=json.dumps(reactions, ensure_ascii=False) if reactions else "",
            duration_sec=parse_duration(duration.get_text()) if duration else None,
            is_forwarded=message.select_one(".tgme_widget_message_forwarded_from") is not None,
        ))
    return posts


def _next_before(soup: BeautifulSoup) -> int | None:
    """Eski postlar sahifasining raqami ("before=1659")."""
    link = soup.select_one("a.tme_messages_more[href*='before=']")
    match = re.search(r"before=(\d+)", link["href"]) if link else None
    return int(match.group(1)) if match else None


def _collect_one(account: Account, client: HttpClient, context) -> Result:
    options = context.settings.platform("telegram")
    landing = client.get(f"https://t.me/{account.handle}")
    if landing.status_code != 200:
        status = BLOCKED if landing.status_code in (403, 429) else ERROR
        return Result(account, status, SOURCE, message=f"HTTP {landing.status_code}")

    info = parse_landing(landing.text)
    if not info["found"]:
        return Result(account, NOT_FOUND, SOURCE, message="t.me bunday hisobni ko'rsatmadi")
    metrics = {"followers": info["followers"], "monthly_users": info["monthly_users"]}
    kind = info["kind"]
    if kind != "channel":
        has_numbers = any(v is not None for v in metrics.values())
        return Result(account, OK if has_numbers else NO_DATA, SOURCE, metrics, kind=kind,
                      message="" if has_numbers else "Ochiq statistika yo'q")

    posts: dict[str, Post] = {}
    before: int | None = None
    complete = False
    for page in range(int(options["max_pages"])):
        params = {"before": before} if before else None
        response = client.get(f"https://t.me/s/{account.handle}", params=params)
        if "/s/" not in response.url:
            return Result(account, PARTIAL, SOURCE, metrics, kind=kind,
                          message="Kanal postlarni brauzerda ko'rsatmaydi")
        if response.status_code != 200:
            return Result(account, PARTIAL, SOURCE, metrics, list(posts.values()), kind,
                          f"Postlar sahifasi: HTTP {response.status_code}")
        soup = BeautifulSoup(response.text, "lxml")
        if page == 0:
            metrics.update(parse_counters(soup))
        batch = parse_messages(soup, context.settings.text_limit)
        posts.update({p.post_id: p for p in batch if p.published_at >= context.since})
        following = _next_before(soup)
        oldest = min((p.published_at for p in batch), default=None)
        if following is None or following == before or (oldest and oldest < context.since):
            complete = True
            break
        before = following

    found = list(posts.values())
    # Kanalda reaksiyalar yoqilgan bo'lsa, reaksiyasiz post "0", yoqilmagan bo'lsa "noma'lum".
    if any(p.likes is not None for p in found):
        for post in found:
            post.likes = post.likes or 0
    return Result(account, OK, SOURCE, metrics, found, kind,
                  "" if complete else "max_pages chegarasiga yetildi: eski postlar olinmadi")


def collect(accounts: list[Account], context) -> Iterator[Result]:
    options = context.settings.platform("telegram")
    client = HttpClient(float(options["request_interval"]))
    with ThreadPoolExecutor(max_workers=int(options["workers"])) as pool:
        futures = {pool.submit(_collect_one, a, client, context): a for a in accounts}
        for future in as_completed(futures):
            try:
                yield future.result()
            except Exception as error:  # bitta kanal xatosi qolganlarini to'xtatmasin
                yield Result(futures[future], ERROR, SOURCE, message=redact(error))
