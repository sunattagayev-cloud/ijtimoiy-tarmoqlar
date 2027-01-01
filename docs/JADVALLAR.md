# Jadvallar tavsifi

Hamma fayl CSV, kodlash UTF-8, ajratuvchi vergul. Vaqtlar Toshkent vaqtida. **Bo'sh katak = noma'lum**, `0` = haqiqiy nol.

## Bog'lanishlar

```
accounts (account_id) ──< account_daily (account_id, date)
accounts (account_id) ──< posts (account_id, post_id)
posts    (post_id)    ──< post_daily (post_id, date)
```

Bitta hisobni ikki tashkilot ko'rsatgan bo'lsa (masalan, `uzrailways_uz`), u bir marta yig'iladi: birinchi tashkilot `org_name` da, qolganlari `also_used_by` da. Shunda sektor yig'indilarida ikki marta hisoblanmaydi.

## accounts.csv

| Ustun | Ma'nosi |
|---|---|
| `account_id` | kalit, masalan `telegram:uzumbank` |
| `platform` | telegram, youtube, instagram, facebook |
| `sector`, `org_name` | Excel ro'yxatidan |
| `also_used_by` | shu hisobni ko'rsatgan boshqa tashkilotlar |
| `title` | hisobning platformadagi nomi: ro'yxatdagi tashkilot bilan solishtirish uchun |
| `kind` | channel, bot, group, user, page, profile |
| `active` | hozirgi ro'yxatda bormi: yes / no |
| `first_seen` | birinchi yig'ilgan kun |

## account_daily

| Ustun | Ma'nosi |
|---|---|
| `date`, `account_id` | kalit |
| `status` | quyidagi jadvalga qarang |
| `followers` | obunachilar (Telegram guruhida a'zolar) |
| `following` | obunalar (Instagram, Facebook) |
| `posts_total` | jami postlar yoki videolar (YouTube, Instagram) |
| `views_total` | kanalning jami ko'rishlari (YouTube) |
| `photos`, `videos`, `files`, `links` | Telegram hisoblagichlari (1000 dan kattasi yaxlitlangan) |
| `monthly_users` | bot foydalanuvchilari, Telegram ko'rsatsa |
| `page_likes`, `talking_about`, `were_here` | Facebook sahifa ko'rsatkichlari |
| `source` | ma'lumot qayerdan olingani |
| `message` | izoh yoki xato matni |

| `status` | Ma'nosi |
|---|---|
| `ok` | olindi |
| `partial` | faqat bir qismi olindi (masalan, kanal postlarni brauzerda ko'rsatmaydi) |
| `no_data` | hisob bor, lekin ochiq statistikasi yo'q (bot, shaxsiy Instagram, Facebook guruhi) |
| `not_found` | havola ishlamaydi: Excel ro'yxatini tekshiring |
| `login_required` | sahifani faqat login qilganlar ko'radi (Facebook) |
| `blocked` | sayt so'rovni rad etdi |
| `error` | texnik xato |

## posts

| Ustun | Ma'nosi |
|---|---|
| `post_id` | kalit |
| `account_id`, `published_at`, `url`, `text` | post haqida (matn 1000 belgigacha; YouTube'da video nomi) |
| `type` | text, photo, video, album, reel, live, poll, document, audio, video_note, link, app_only (mazmuni faqat Telegram ilovasida ochiladi), other |
| `views`, `likes`, `comments`, `shares` | oxirgi yig'ilgan qiymat. Telegram'da `likes` = hamma reaksiyalar yig'indisi |
| `reactions` | reaksiyalar turi bo'yicha, JSON: `{"👍": 57, "❤": 26}` |
| `duration_sec` | video yoki audio davomiyligi |
| `is_forwarded` | Telegram'da boshqa kanaldan ulashilganmi |
| `updated_at` | ko'rsatkichlar oxirgi yangilangan kun |

Fayl nomi post **chop etilgan** oyga qarab: `posts/2027-01.csv`. Post chiqqanidan keyin 30 kun davomida har kuni yangilanadi.

## post_daily

`date`, `post_id`, `views`, `likes`, `comments`, `shares`. Post ko'rishlari kundan kunga qanday o'sganini ko'rsatadi.

## marts/accounts_latest.csv

| Ustun | Hisoblash |
|---|---|
| `followers_change_1d / 7d / 30d` | bugungi obunachilar − N kun oldingi. Shu ikki kundan biri yo'q bo'lsa, bo'sh |
| `posts_7d`, `posts_30d` | shu davrda chiqqan postlar |
| `avg_views_30d`, `avg_likes_30d`, `avg_comments_30d` | 30 kunlik postlar o'rtachasi |
| `view_rate_30d_pct` | o'rtacha ko'rish ÷ obunachilar × 100 |
| `engagement_rate_30d_pct` | (o'rtacha like + o'rtacha izoh) ÷ obunachilar × 100 |

Faollik foizini platformalar orasida to'g'ridan-to'g'ri solishtirmang: Telegram'da izohlar, Facebook'ning ochiq usulida postlar yo'q.

## Power BI va Excel

**Bitta jadval.** Get Data → Web → manzil:

```
https://raw.githubusercontent.com/sunattagayev-cloud/ijtimoiy-tarmoqlar/main/data/marts/accounts_latest.csv
```

**Oylik fayllar to'plami** (`account_daily`, `posts`, `post_daily`). Repo'ni GitHub Desktop bilan kompyuterga oling, keyin Get Data → Folder → papkani tanlang → Combine. Yangilash uchun GitHub Desktop'da **Pull**, keyin Power BI'da **Refresh**.

**Python:**

```python
import pandas as pd
from pathlib import Path

daily = pd.concat(pd.read_csv(f) for f in sorted(Path("data/account_daily").glob("*.csv")))
accounts = pd.read_csv("data/accounts.csv")
by_sector = (daily.merge(accounts, on="account_id")
             .groupby(["date", "platform", "sector"])["followers"].sum())
```
