import json

import pytest

from collector.models import PlatformStop
from collector.sources import facebook, instagram, telegram, youtube
from conftest import FakeResponse

LANDING = """<html><body><div class="tgme_page">
<div class="tgme_page_title"><span>Uzum Bank</span></div>
<div class="tgme_page_extra">93 813 subscribers</div>
<div class="tgme_page_action"><a class="tgme_action_button_new">View in Telegram</a></div>
</div></body></html>"""


def message(post_id, when, views="1.2K", body="", reactions="", extra_class=""):
    return f"""<div class="tgme_widget_message_wrap"><div class="tgme_widget_message {extra_class}"
 data-post="{post_id}">{body}
 <div class="tgme_widget_message_reactions">{reactions}</div>
 <span class="tgme_widget_message_views">{views}</span>
 <a class="tgme_widget_message_date"><time datetime="{when}">10:00</time></a></div></div>"""


def preview(messages, before=None):
    more = (f'<a href="/s/uzumbank?before={before}" class="tme_messages_more"></a>'
            if before else "")
    return f"""<html><body>
<div class="tgme_channel_info_counter"><span class="counter_value">782</span> <span class="counter_type">photos</span></div>
<div class="tgme_channel_info_counter"><span class="counter_value">2.81K</span> <span class="counter_type">links</span></div>
{more}{messages}</body></html>"""


REACTIONS = ('<span class="tgme_reaction"><i class="emoji"><b>👍</b></i>57</span>'
             '<span class="tgme_reaction"><tg-emoji></tg-emoji>1.1K</span>'
             '<span class="tgme_reaction tgme_reaction_paid"><i></i>9</span>')


def test_telegram_channel(account, context, fake_get):
    newest = preview(
        message("uzumbank/20", "2026-12-28T05:41:00+00:00", reactions=REACTIONS,
                body='<a class="tgme_widget_message_video_player"><time class="message_video_duration">0:16</time></a>'
                     '<div class="tgme_widget_message_text js-message_text">Salom<br/>dunyo</div>')
        + message("uzumbank/21", "2026-12-29T05:41:00+00:00", extra_class="service_message"),
        before=20)
    older = preview(
        message("uzumbank/18", "2026-12-10T05:41:00+00:00",
                body='<div class="tgme_widget_message_text js-message_text">Matn</div>')
        + message("uzumbank/5", "2026-11-01T05:41:00+00:00"), before=5)

    def route(url, params):
        if "/s/" not in url:
            return FakeResponse(LANDING, url)
        return FakeResponse(older if params.get("before") == 20 else newest, url)

    calls = fake_get(route)
    [result] = telegram.collect([account("telegram", "uzumbank")], context)
    assert result.status == "ok" and result.kind == "channel"
    assert result.metrics == {"followers": 93813, "monthly_users": None, "photos": 782,
                              "videos": 0, "files": 0, "links": 2810}
    assert len(calls) == 3  # eski post uchragach, keyingi sahifa so'ralmaydi
    posts = {p.post_id: p for p in result.posts}
    assert set(posts) == {"telegram:uzumbank/20", "telegram:uzumbank/18"}
    video = posts["telegram:uzumbank/20"]
    assert (video.type, video.views, video.likes, video.duration_sec, video.text) == (
        "video", 1200, 1157, 16, "Salom dunyo")
    assert json.loads(video.reactions) == {"👍": 57, "custom": 1100, "paid_stars": 9}
    assert posts["telegram:uzumbank/18"].likes == 0  # kanalda reaksiyalar yoqilgan


def test_telegram_without_reactions_keeps_likes_unknown(account, context, fake_get):
    page = preview(message("nbu/1", "2026-12-28T05:41:00+00:00"))
    fake_get(lambda url, params: FakeResponse(page if "/s/" in url else LANDING, url))
    [result] = telegram.collect([account("telegram", "nbu_")], context)
    assert result.posts[0].likes is None


@pytest.mark.parametrize("html, status, kind", [
    ('<div class="tgme_page_description">If you have Telegram, you can contact</div>',
     "not_found", ""),
    ('<div class="tgme_page_description">If you have Telegram, you can view posts</div>'
     '<a href="/s/mpay_uz">Preview channel</a>', "no_data", "channel"),
    ('<div class="tgme_page_title">Bot</div><div class="tgme_page_extra">@x_bot</div>'
     '<div class="tgme_page_action">Start Bot</div>', "no_data", "bot"),
    ('<div class="tgme_page_title">Bot</div><div class="tgme_page_extra">@x1_bot</div>'
     '<div class="tgme_page_extra">67 469 monthly users</div>'
     '<div class="tgme_page_action">Start Bot</div>', "ok", "bot"),
    ('<div class="tgme_page_title">G</div><div class="tgme_page_extra">1 234 members, 56 online</div>',
     "ok", "group"),
])
def test_telegram_other_kinds(account, context, fake_get, html, status, kind):
    fake_get(lambda url, params: FakeResponse(html, url))
    [result] = telegram.collect([account("telegram", "x_bot")], context)
    assert (result.status, result.kind) == (status, kind)


def test_telegram_landing_numbers():
    page = '<div class="tgme_page_title">T</div><div class="tgme_page_extra">{}</div>'
    bot = telegram.parse_landing(page.format('@x1_bot</div><div class="tgme_page_extra">67 469 monthly users'))
    assert (bot["kind"], bot["monthly_users"]) == ("bot", 67469)
    assert telegram.parse_landing(page.format("no members"))["followers"] == 0
    assert telegram.parse_landing(page.format("1 234 members, 56 online"))["followers"] == 1234
    assert telegram.parse_landing(page.format("1 subscriber"))["followers"] == 1


def test_telegram_app_only_post_and_empty_counters(account, context, fake_get):
    page = ('<div class="tgme_channel_info_counter"><span class="counter_value">3</span>'
            '<span class="counter_type">subscribers</span></div>'
            + message("kanal/7", "2026-12-28T05:41:00+00:00",
                      body="<div>Please open Telegram to view this post</div>"))
    fake_get(lambda url, params: FakeResponse(page if "/s/" in url else LANDING, url))
    [result] = telegram.collect([account("telegram", "kanal")], context)
    assert result.posts[0].type == "app_only" and result.posts[0].views == 1200
    assert result.metrics["photos"] == 0 and result.title == "Uzum Bank"


def test_telegram_closed_preview_is_partial(account, context, fake_get):
    fake_get(lambda url, params: FakeResponse(LANDING, "https://t.me/uzumbank"))
    [result] = telegram.collect([account("telegram", "uzumbank")], context)
    assert result.status == "partial" and result.metrics["followers"] == 93813


def youtube_route(url, params):
    if url.endswith("/channels"):
        if params.get("forHandle") == "@yoq":
            return FakeResponse({"pageInfo": {"totalResults": 0}})
        return FakeResponse({"items": [{
            "statistics": {"viewCount": "1000", "subscriberCount": "50",
                           "hiddenSubscriberCount": False, "videoCount": "7"},
            "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
    if url.endswith("/playlistItems"):
        return FakeResponse({"nextPageToken": "B", "items": [
            {"contentDetails": {"videoId": "a", "videoPublishedAt": "2026-12-20T10:00:00Z"}},
            {"contentDetails": {"videoId": "deleted"}},
            {"contentDetails": {"videoId": "old", "videoPublishedAt": "2026-01-01T10:00:00Z"}}]})
    return FakeResponse({"items": [{
        "id": "a", "snippet": {"title": "T", "publishedAt": "2026-12-20T10:00:00Z"},
        "statistics": {"viewCount": "300", "commentCount": "2"},
        "contentDetails": {"duration": "PT1M5S"}}]})


def test_youtube(account, context, fake_get):
    calls = fake_get(youtube_route)
    found, missing = youtube.collect(
        [account("youtube", "@bank"), account("youtube", "@yoq")], context)
    assert found.metrics == {"followers": 50, "posts_total": 7, "views_total": 1000}
    [post] = found.posts
    assert (post.post_id, post.views, post.likes, post.comments, post.duration_sec) == (
        "youtube:a", 300, None, 2, 65)
    assert missing.status == "not_found"
    assert all("key" not in c.params and c.headers["X-goog-api-key"] == "k" for c in calls)


def test_youtube_stops_when_quota_is_over(account, context, fake_get):
    fake_get(lambda url, params: FakeResponse(
        {"error": {"message": "quota", "errors": [{"reason": "quotaExceeded"}]}}, status=403))
    with pytest.raises(PlatformStop):
        list(youtube.collect([account("youtube", "@bank")], context))


def instagram_route(url, params):
    fields = params["fields"]
    if "username(shaxsiy)" in fields:
        return FakeResponse({"error": {"code": 110, "error_subcode": 2207013,
                                       "message": "Invalid user id"}}, status=400)
    if ".after(C1)" in fields:
        media = {"data": [{"id": "2", "timestamp": "2026-11-01T10:00:00+0000",
                           "media_type": "IMAGE"}]}
        return FakeResponse({"business_discovery": {"media": media}})
    media = {"data": [{"id": "1", "timestamp": "2026-12-20T10:00:00+0000", "caption": "Salom",
                       "media_type": "VIDEO", "media_product_type": "REELS", "like_count": 12,
                       "comments_count": 3, "view_count": 900, "permalink": "https://i/1"}],
             "paging": {"cursors": {"after": "C1"}}}
    return FakeResponse({"business_discovery": {
        "followers_count": 5000, "follows_count": 10, "media_count": 321, "media": media}})


def test_instagram(account, context, fake_get):
    fake_get(instagram_route)
    found, personal = instagram.collect(
        [account("instagram", "nbu.official"), account("instagram", "shaxsiy")], context)
    assert found.metrics == {"followers": 5000, "following": 10, "posts_total": 321}
    [post] = found.posts
    assert (post.type, post.likes, post.comments, post.views) == ("reel", 12, 3, 900)
    assert personal.status == "no_data"


def test_expired_token_stops_platform(account, context, fake_get):
    fake_get(lambda url, params: FakeResponse(
        {"error": {"code": 190, "message": "Session has expired"}}, status=400))
    with pytest.raises(PlatformStop, match="Token"):
        list(instagram.collect([account("instagram", "a")], context))
    with pytest.raises(PlatformStop, match="Token"):
        list(facebook.collect([account("facebook", "a")], context))


def test_meta_limit_waits_then_continues(account, context, fake_get, monkeypatch):
    pauses = []
    monkeypatch.setattr("collector.sources.graph.time.sleep", pauses.append)
    answers = [FakeResponse({"error": {"code": 4, "message": "limit"}}, status=403)]

    def route(url, params):
        if answers:
            return answers.pop()
        return FakeResponse({"business_discovery": {"followers_count": 7}},
                            headers={"x-app-usage": '{"call_count":10,"total_time":81}'})

    fake_get(route)
    [result] = instagram.collect([account("instagram", "a")], context)
    assert result.metrics["followers"] == 7
    assert pauses == [300, 300]  # biri chegara tugagani, biri 81% sarf uchun


def test_meta_limit_gives_up_eventually(account, context, fake_get, monkeypatch):
    monkeypatch.setattr("collector.sources.graph.time.sleep", lambda seconds: None)
    fake_get(lambda url, params: FakeResponse({"error": {"code": 4, "message": "limit"}}, status=403))
    with pytest.raises(PlatformStop, match="limiti"):
        list(instagram.collect([account("instagram", "a")], context))


def test_facebook_graph(account, context, fake_get):
    def route(url, params):
        if url.endswith("/uznbu"):
            return FakeResponse({"id": "77", "fan_count": 9726, "followers_count": 9810,
                                 "talking_about_count": 45})
        return FakeResponse({"data": [{
            "id": "77_1", "created_time": "2026-12-31T04:02:00+0000", "message": "Yangi yil",
            "permalink_url": "https://f/1", "shares": {"count": 4},
            "attachments": {"data": [{"media_type": "photo"}]},
            "reactions": {"summary": {"total_count": 9}},
            "r_like": {"summary": {"total_count": 7}}, "r_love": {"summary": {"total_count": 2}},
            "comments": {"summary": {"total_count": 1}}}]})

    fake_get(route)
    [result] = facebook.collect([account("facebook", "uznbu", "page")], context)
    assert result.metrics["followers"] == 9810 and result.metrics["page_likes"] == 9726
    [post] = result.posts
    assert (post.type, post.likes, post.comments, post.shares) == ("photo", 9, 1, 4)
    assert json.loads(post.reactions) == {"like": 7, "love": 2}
