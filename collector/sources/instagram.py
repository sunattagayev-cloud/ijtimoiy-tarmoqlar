"""Instagram: rasmiy Graph API, Business Discovery (META_ACCESS_TOKEN + IG_USER_ID).

Faqat professional (Business yoki Creator) hisoblar ko'rinadi. Shaxsiy turdagi hisoblar
"no_data" holati bilan qaytadi.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterator

from ..models import ERROR, NO_DATA, OK, Account, PlatformStop, Post, Result
from ..textutil import clean_text, redact
from .graph import GraphApi, GraphError

SOURCE = "instagram_graph_api"
MEDIA_FIELDS = ("id,caption,media_type,media_product_type,permalink,timestamp,"
                "like_count,comments_count,view_count")
TYPES = {"IMAGE": "photo", "VIDEO": "video", "CAROUSEL_ALBUM": "album"}
PAGE_SIZE = 25  # katta sahifalar Meta'ning soatlik chegarasini tezroq tugatadi
MISSING_SUBCODE = 2207013  # foydalanuvchi topilmadi yoki professional hisob emas


def configured(settings, env) -> str | None:
    missing = [k for k in ("META_ACCESS_TOKEN", "IG_USER_ID") if not env.get(k)]
    return f"{', '.join(missing)} kiritilmagan" if missing else None


def _post(item: dict, text_limit: int) -> Post:
    kind = "reel" if item.get("media_product_type") == "REELS" else TYPES.get(
        item.get("media_type", ""), "other")
    return Post(
        post_id=f"instagram:{item['id']}",
        published_at=datetime.fromisoformat(item["timestamp"]),
        type=kind,
        url=item.get("permalink", ""),
        text=clean_text(item.get("caption"), text_limit),
        views=item.get("view_count"),
        likes=item.get("like_count"),       # egasi yashirgan bo'lsa API bu maydonni bermaydi
        comments=item.get("comments_count"),
    )


def _collect_one(account: Account, api: GraphApi, user_id: str, context) -> Result:
    options = context.settings.platform("instagram")
    metrics: dict[str, int | None] = {}
    posts: list[Post] = []
    cursor = title = ""
    for page in range(int(options["max_pages"])):
        after = f".after({cursor})" if cursor else ""
        profile = "name,followers_count,follows_count,media_count," if page == 0 else ""
        fields = (f"business_discovery.username({account.handle})"
                  f"{{{profile}media.limit({PAGE_SIZE}){after}{{{MEDIA_FIELDS}}}}}")
        data = api.call(user_id, fields=fields)["business_discovery"]
        if page == 0:
            title = clean_text(data.get("name"))
            metrics = {
                "followers": data.get("followers_count"),
                "following": data.get("follows_count"),
                "posts_total": data.get("media_count"),
            }
        media = data.get("media", {})
        batch = [_post(item, context.settings.text_limit) for item in media.get("data", [])]
        posts += [p for p in batch if p.published_at >= context.since]
        cursor = media.get("paging", {}).get("cursors", {}).get("after", "")
        if not cursor or not batch or min(p.published_at for p in batch) < context.since:
            break
    return Result(account, OK, SOURCE, metrics, posts, "profile", title=title)


def collect(accounts: list[Account], context) -> Iterator[Result]:
    options = context.settings.platform("instagram")
    api = GraphApi(context.env["META_ACCESS_TOKEN"], options["api_version"],
                   float(options["request_interval"]))
    for account in accounts:
        try:
            yield _collect_one(account, api, context.env["IG_USER_ID"], context)
        except PlatformStop:
            raise
        except GraphError as error:
            if error.subcode == MISSING_SUBCODE or error.code == 110:
                yield Result(account, NO_DATA, SOURCE, kind="profile",
                             message="Topilmadi yoki professional hisob emas")
            else:
                yield Result(account, ERROR, SOURCE, message=redact(error))
        except Exception as error:
            yield Result(account, ERROR, SOURCE, message=redact(error))
