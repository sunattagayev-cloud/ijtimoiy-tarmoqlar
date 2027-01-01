"""Facebook: ikki usul.

1. FB_ACCESS_TOKEN bo'lsa: rasmiy Graph API (ilovada "Page Public Content Access" ruxsati kerak).
   Obunachilar, postlar, reaksiyalar, izohlar va ulashishlar olinadi.
2. Token bo'lmasa: sahifaning login qilmagan odamga ko'rinadigan qismidan obunachilar soni.
   Dastur hisobga kirmaydi va o'zini yashirmaydi. Ayrim sahifalarni Facebook faqat login
   qilganlarga ko'rsatadi: ular "login_required" bo'ladi va shu kuni qayta so'ralmaydi.
   Ketma-ket ko'p sahifa login so'rasa, yig'ish to'xtaydi.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from typing import Iterator

from ..models import (ERROR, LOGIN, NO_DATA, NOT_FOUND, OK, Account, PlatformStop, Post, Result)
from ..textutil import clean_text, parse_count, redact
from .graph import GraphApi, GraphError

GRAPH_SOURCE = "facebook_graph_api"
PUBLIC_SOURCE = "facebook_public_page"
MAX_CONSECUTIVE_LOGINS = 20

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
    if env.get("FB_ACCESS_TOKEN") or settings.platform("facebook").get("public_pages"):
        return None
    return "FB_ACCESS_TOKEN kiritilmagan, public_pages o'chirilgan"


# --- 1-usul: Graph API -------------------------------------------------------------------

def _total(item: dict, edge: str) -> int | None:
    return item.get(edge, {}).get("summary", {}).get("total_count")


def _graph_post(item: dict, text_limit: int) -> Post:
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


def _graph_one(account: Account, api: GraphApi, context) -> Result:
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
        posts += [_graph_post(item, context.settings.text_limit) for item in answer.get("data", [])]
        paging = answer.get("paging", {})
        if "next" not in paging:
            break
        params["after"] = paging["cursors"]["after"]
    return Result(account, OK, GRAPH_SOURCE, metrics, posts, "page",
                  title=clean_text(page.get("name")))


def _collect_graph(accounts: list[Account], context) -> Iterator[Result]:
    options = context.settings.platform("facebook")
    api = GraphApi(context.env["FB_ACCESS_TOKEN"], options["api_version"],
                   float(options["request_interval"]))
    for account in accounts:
        try:
            yield _graph_one(account, api, context)
        except PlatformStop:
            raise
        except GraphError as error:
            status = NOT_FOUND if error.code in (100, 803) else ERROR
            yield Result(account, status, GRAPH_SOURCE, message=redact(error))
        except Exception as error:
            yield Result(account, ERROR, GRAPH_SOURCE, message=redact(error))


# --- 2-usul: ochiq sahifa ----------------------------------------------------------------

def parse_public_page(url: str, description: str, body: str) -> tuple[str, dict, str]:
    """Brauzerda ochilgan sahifadan (holat, ko'rsatkichlar, izoh)."""
    if re.search(r"/(login|checkpoint)\b", url):
        return LOGIN, {}, "Facebook bu sahifani login qilmaganlarga ko'rsatmaydi"

    def find(pattern: str, *texts: str) -> int | None:
        for text in texts:
            match = re.search(rf"(\d[\d.,]*\s?[KMB]?)\s+{pattern}", text, flags=re.IGNORECASE)
            if match:
                return parse_count(match.group(1))
        return None

    metrics = {
        "followers": find(r"followers?\b", description, body),
        "following": find(r"following\b", body),
        "page_likes": find(r"likes?\b", description),
        "talking_about": find(r"talking about this", description),
        "were_here": find(r"were here", description),
    }
    if metrics["followers"] is not None or metrics["page_likes"] is not None:
        return OK, metrics, ""
    if re.search(r"(content|page) isn.t available", body, flags=re.IGNORECASE):
        return NOT_FOUND, {}, "Sahifa mavjud emas yoki yopiq"
    if re.search(r"log in to|you must log in", body, flags=re.IGNORECASE) and len(body) < 1500:
        return LOGIN, {}, "Facebook bu sahifani login qilmaganlarga ko'rsatmaydi"
    return NO_DATA, {}, "Sahifada obunachilar soni ko'rinmadi"


def _browser():
    from selenium import webdriver

    options = webdriver.ChromeOptions()
    for argument in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                     "--disable-notifications", "--lang=en-US", "--window-size=1280,1600"):
        options.add_argument(argument)
    options.add_experimental_option("prefs", {"intl.accept_languages": "en-US,en"})
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(45)
    return driver


def _read_page(driver, url: str) -> tuple[str, dict, str]:
    from selenium.webdriver.common.by import By

    driver.get(url)
    outcome: tuple[str, dict, str] = (NO_DATA, {}, "")
    for _ in range(4):  # sahifa qismlari asta-sekin yuklanadi
        time.sleep(1.5)
        metas = driver.find_elements(By.CSS_SELECTOR, 'meta[name="description"]')
        description = (metas[0].get_attribute("content") or "") if metas else ""
        body = driver.execute_script("return document.body ? document.body.innerText : ''")
        outcome = parse_public_page(driver.current_url, description, body)
        if outcome[0] != NO_DATA:
            break
    return outcome


def _collect_public(accounts: list[Account], context) -> Iterator[Result]:
    interval = float(context.settings.platform("facebook")["public_interval"])
    driver = _browser()
    logins = 0
    try:
        for account in accounts:
            if account.kind == "group":
                yield Result(account, NO_DATA, PUBLIC_SOURCE, kind="group",
                             message="Bu sahifa emas, guruh havolasi")
                continue
            try:
                status, metrics, message = _read_page(driver, account.url)
            except Exception as error:
                status, metrics, message = ERROR, {}, redact(str(error).splitlines()[0])
            title = driver.title.split("|")[0].strip() if status == OK else ""
            yield Result(account, status, PUBLIC_SOURCE, metrics, kind="page", message=message,
                         title=clean_text(title))
            logins = logins + 1 if status == LOGIN else 0
            if logins >= MAX_CONSECUTIVE_LOGINS:
                raise PlatformStop(f"Facebook ketma-ket {logins} ta sahifada login so'radi, to'xtatildi")
            time.sleep(interval)
    finally:
        driver.quit()


def collect(accounts: list[Account], context) -> Iterator[Result]:
    if context.env.get("FB_ACCESS_TOKEN"):
        yield from _collect_graph(accounts, context)
    else:
        yield from _collect_public(accounts, context)
