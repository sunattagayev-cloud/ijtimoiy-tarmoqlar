"""Facebook: rasmiy Graph API (FB_ACCESS_TOKEN).

Begona sahifalarni o'qish uchun Meta ilovasida "Page Public Content Access" ruxsati bo'lishi kerak.
Login qilmasdan ochiq sahifani o'qish usuli sinab ko'rilgan: Facebook taxminan 10 ta sahifadan
keyin login talab qiladi, shuning uchun u yuzlab sahifalar uchun yaramaydi.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Iterator

from ..models import ERROR, NO_DATA, NOT_FOUND, OK, Account, PlatformStop, Post, Result
from ..textutil import clean_text, redact
from .graph import GraphApi, GraphError

SOURCE = "facebook_graph_api"

PAGE_FIELDS = "id,name,fan_count,followers_count,talking_about_count,were_here_count"
REACTIONS = ("LIKE", "LOVE", "HAHA", "WOW", "SAD", "ANGRY", "CARE")
POST_FIELDS = (
    "id,created_time,message,permalink_url,status_type,shares,"
    "attachments{media_type},comments.summary(true).limit(0),"
    "reactions.summary(total_count).limit(0),"
    + ",".join(f"reactions.type({r}).summary(total_count).limit(0).as(r_{r.lower()})"
               for r in REACTIONS)
)
MEDIA_TYPES = {"photo": "photo", "video": "video", "album": "album", "link": "link"}


def configured(settings, env) -> str | None:
    return None if env.get("FB_ACCESS_TOKEN") else "FB_ACCESS_TOKEN kiritilmagan"


def _total(item: dict, edge: str) -> int | None:
    return item.get(edge, {}).get("summary", {}).get("total_count")


def _post(item: dict, text_limit: int) -> Post:
    attachments = item.get("attachments", {}).get("data", [])
    media = attachments[0].get("media_type", "") if attachments else ""
    breakdown = {r.lower(): _total(item, f"r_{r.lower()}") for r in REACTIONS}
    breakdown = {k: v for k, v in breakdown.items() if v}
    return Post(
        post_id=f"facebook:{item['id']}",
        published_at=datetime.fromisoformat(item["created_time"]),
        type=MEDIA_TYPES.get(media, "other" if media else "text"),
        url=item.get("permalink_url", ""),
        text=clean_text(item.get("message"), text_limit),
        likes=_total(item, "reactions"),
        comments=_total(item, "comments"),
        shares=item.get("shares", {}).get("count", 0),
        reactions=json.dumps(breakdown, ensure_ascii=False) if breakdown else "",
    )


def _collect_one(account: Account, api: GraphApi, context) -> Result:
    options = context.settings.platform("facebook")
    page = api.call(account.handle, fields=PAGE_FIELDS)
    metrics = {
        "followers": page.get("followers_count"),
        "page_likes": page.get("fan_count"),
        "talking_about": page.get("talking_about_count"),
        "were_here": page.get("were_here_count"),
    }
    posts: list[Post] = []
    params = {"fields": POST_FIELDS, "since": int(context.since.timestamp()), "limit": 50}
    for _ in range(int(options["max_pages"])):
        answer = api.call(f"{page['id']}/posts", **params)
        posts += [_post(item, context.settings.text_limit) for item in answer.get("data", [])]
        paging = answer.get("paging", {})
        if "next" not in paging:
            break
        params["after"] = paging["cursors"]["after"]
    return Result(account, OK, SOURCE, metrics, posts, "page",
                  title=clean_text(page.get("name")))


def collect(accounts: list[Account], context) -> Iterator[Result]:
    options = context.settings.platform("facebook")
    api = GraphApi(context.env["FB_ACCESS_TOKEN"], options["api_version"],
                   float(options["request_interval"]))
    for account in accounts:
        if account.kind == "group":
            yield Result(account, NO_DATA, SOURCE, kind="group",
                         message="Bu sahifa emas, guruh havolasi")
            continue
        try:
            yield _collect_one(account, api, context)
        except PlatformStop:
            raise
        except GraphError as error:
            status = NOT_FOUND if error.code in (100, 803) else ERROR
            yield Result(account, status, SOURCE, message=redact(error))
        except Exception as error:
            yield Result(account, ERROR, SOURCE, message=redact(error))
