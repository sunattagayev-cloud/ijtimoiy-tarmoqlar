"""YouTube: rasmiy YouTube Data API v3 (YOUTUBE_API_KEY).

Kunlik sarf: har kanalga taxminan 3 birlik (bepul limit 10 000 birlik).
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterator

from ..http import HttpClient
from ..models import ERROR, NOT_FOUND, OK, PARTIAL, Account, PlatformStop, Post, Result
from ..textutil import clean_text, parse_iso_duration, redact

SOURCE = "youtube_api"
API = "https://www.googleapis.com/youtube/v3"
STOP_REASONS = {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "accessNotConfigured",
                "forbidden", "ipRefererBlocked"}


def configured(settings, env) -> str | None:
    return None if env.get("YOUTUBE_API_KEY") else "YOUTUBE_API_KEY kiritilmagan"


class _Api:
    def __init__(self, key: str, interval: float):
        self._client = HttpClient(interval)
        self._headers = {"X-goog-api-key": key}  # kalit havolada emas: log'ga tushmaydi

    def call(self, resource: str, **params) -> dict | None:
        """JSON javob; 404 bo'lsa None."""
        response = self._client.get(f"{API}/{resource}", params=params, headers=self._headers)
        if response.status_code == 200:
            return response.json()
        try:
            error = response.json().get("error", {})
        except ValueError:
            error = {}
        reasons = {e.get("reason") for e in error.get("errors", [])}
        message = redact(error.get("message") or f"HTTP {response.status_code}")
        if response.status_code == 404:
            return None
        if response.status_code in (401, 403) or reasons & STOP_REASONS or "API key" in message:
            raise PlatformStop(f"YouTube API: {message}")
        raise RuntimeError(message)


def _int(value: str | None) -> int | None:
    return int(value) if value is not None else None


def _recent_video_ids(api: _Api, playlist: str, since: datetime, max_pages: int) -> list[str]:
    ids: list[str] = []
    token: str | None = None
    for _ in range(max_pages):
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
        if token:
            params["pageToken"] = token
        page = api.call("playlistItems", **params)
        if page is None:  # kanalda hali video yo'q
            break
        dates = []
        for item in page.get("items", []):
            details = item["contentDetails"]
            if "videoPublishedAt" not in details:  # o'chirilgan yoki yopiq video
                continue
            published = datetime.fromisoformat(details["videoPublishedAt"])
            dates.append(published)
            if published >= since:
                ids.append(details["videoId"])
        token = page.get("nextPageToken")
        if not token or (dates and min(dates) < since):
            break
    return ids


def _videos(api: _Api, ids: list[str], text_limit: int) -> list[Post]:
    posts: list[Post] = []
    for start in range(0, len(ids), 50):
        page = api.call("videos", part="snippet,statistics,contentDetails,liveStreamingDetails",
                        id=",".join(ids[start:start + 50]), maxResults=50)
        for item in (page or {}).get("items", []):
            stats, snippet = item.get("statistics", {}), item["snippet"]
            posts.append(Post(
                post_id=f"youtube:{item['id']}",
                published_at=datetime.fromisoformat(snippet["publishedAt"]),
                type="live" if "liveStreamingDetails" in item else "video",
                url=f"https://www.youtube.com/watch?v={item['id']}",
                text=clean_text(snippet.get("title"), text_limit),
                views=_int(stats.get("viewCount")),
                likes=_int(stats.get("likeCount")),
                comments=_int(stats.get("commentCount")),
                duration_sec=parse_iso_duration(item.get("contentDetails", {}).get("duration")),
            ))
    return posts


def _collect_one(account: Account, api: _Api, context) -> Result:
    selector = ({"forHandle": account.handle} if account.handle.startswith("@")
                else {"id": account.handle})
    answer = api.call("channels", part="snippet,statistics,contentDetails", **selector)
    items = (answer or {}).get("items") or []
    if not items:
        return Result(account, NOT_FOUND, SOURCE, message="API bunday kanalni topmadi")
    stats = items[0]["statistics"]
    title = clean_text(items[0].get("snippet", {}).get("title"))
    hidden = stats.get("hiddenSubscriberCount", False)
    metrics = {
        "followers": None if hidden else _int(stats.get("subscriberCount")),
        "posts_total": _int(stats.get("videoCount")),
        "views_total": _int(stats.get("viewCount")),
    }
    options = context.settings.platform("youtube")
    playlist = items[0]["contentDetails"]["relatedPlaylists"].get("uploads")
    try:
        ids = (_recent_video_ids(api, playlist, context.since, int(options["max_pages"]))
               if playlist else [])
        posts = _videos(api, ids, context.settings.text_limit)
    except PlatformStop:
        raise
    except Exception as error:
        return Result(account, PARTIAL, SOURCE, metrics, kind="channel", message=redact(error),
                      title=title)
    return Result(account, OK, SOURCE, metrics, posts, "channel",
                  "Obunachilar soni yashirilgan" if hidden else "", title)


def collect(accounts: list[Account], context) -> Iterator[Result]:
    options = context.settings.platform("youtube")
    api = _Api(context.env["YOUTUBE_API_KEY"], float(options["request_interval"]))
    for account in accounts:
        try:
            yield _collect_one(account, api, context)
        except PlatformStop:
            raise
        except Exception as error:
            yield Result(account, ERROR, SOURCE, message=redact(error))
