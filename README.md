# Ijtimoiy tarmoqlar monitoringi

Tashkilotlarning Telegram, YouTube, Instagram va Facebook'dagi faolligini **har kecha soat 00:01 da (Toshkent)** avtomatik yig'adi va shu repo'ning `data/` papkasiga yozadi. Har bir yig'ish tugagan, ya'ni oldingi kun sanasi bilan saqlanadi. Kompyuteringiz yoqilgan bo'lishi shart emas: dastur GitHub serverida ishlaydi. GitHub jadvali kechikishi mumkin, shuning uchun dastur 18:43 dan boshlab bir necha marta uyg'onadi va 00:01 gacha kutadi. Tunda va ertalab zaxira urinishlar bor: ular faqat olinmay qolgan hisoblarni so'raydi, hammasi olingan bo'lsa, darhol tugaydi.

## Dashboard

Har yig'ishdan keyin interaktiv dashboard yangilanadi: umumiy holat, tashkilotlar reytingi, kontent tahlili (eng yaxshi vaqt va format), taqqoslash, havolalar holati.

- **Saytda ko'rish.** Bir marta yoqiladi: **Settings** → **Pages** → **Source: GitHub Actions**. Keyin **Actions** → "Dashboard" → **Run workflow**. Manzil: https://sunattagayev-cloud.github.io/ijtimoiy-tarmoqlar/ (sayt hammaga ochiq bo'ladi).
- **Fayl sifatida.** **Actions** → oxirgi "Dashboard" → **Artifacts** → `dashboard`. Bitta HTML fayl, internetsiz ham ochiladi.
- **Kompyuterda.** `python -m collector dashboard`, natija: `output/dashboard/index.html`.

Filtrlar manzil qatorida saqlanadi, shuning uchun havolani nusxalab, boshqa odamga aynan o'sha ko'rinishni yuborsa bo'ladi.

## Nimalar yig'iladi

| Platforma | Manba | Hisob bo'yicha | Har bir post bo'yicha | Kalit |
|---|---|---|---|---|
| Telegram | ochiq `t.me` sahifalari | obunachilar, rasm, video, fayl, havola soni | ko'rishlar, reaksiyalar (turi bilan), tur, matn, vaqt | kerak emas |
| YouTube | rasmiy API | obunachilar, videolar, jami ko'rishlar | ko'rishlar, like, izoh, davomiylik | `YOUTUBE_API_KEY` |
| Instagram | rasmiy Graph API | obunachilar, obunalar, postlar soni | like, izoh, ko'rishlar (Reels), tur, matn | `META_ACCESS_TOKEN`, `IG_USER_ID` |
| Facebook | rasmiy Graph API | obunachilar, sahifa like'lari | reaksiyalar (turi bilan), izoh, ulashish | `FB_ACCESS_TOKEN` (Meta ruxsati kerak) |

Kaliti kiritilmagan platforma xatosiz o'tkazib yuboriladi. Kalitlarni olish va kiritish: [docs/SOZLASH.md](docs/SOZLASH.md).

## Natijalar qayerda

| Fayl | Mazmuni |
|---|---|
| `data/marts/accounts_latest.csv` | **Dashboard uchun tayyor**: har hisobning bugungi holati, 1/7/30 kunlik o'sish, 30 kunlik o'rtacha ko'rish va faollik |
| `data/account_daily/YYYY-MM.csv` | har kun, har hisob: obunachilar va boshqa sonlar |
| `data/posts/YYYY-MM.csv` | postlar, oxirgi ko'rsatkichlari bilan |
| `data/post_daily/YYYY-MM/YYYY-MM-DD.csv` | har kun, har post: ko'rish, like, izohlar tarixi |
| `data/accounts.csv` | hisoblar ma'lumotnomasi (sektor, tashkilot, havola) |
| `data/runs.csv` | yig'ishlar jurnali |

Ustunlar tavsifi va Power BI / Excel'ga ulash: [docs/JADVALLAR.md](docs/JADVALLAR.md).

Excel hisobot ham tayyorlanadi: **Actions** → oxirgi "Kunlik yig'ish" → **Artifacts** → `excel-hisobot` (90 kun saqlanadi).

## Kundalik ishlar

**Tashkilot qo'shish yoki o'chirish.** `config/` papkasidagi tegishli Excel faylni (`telegram_urls.xlsx` va h.k.) o'zgartirib, repo'ga qayta yuklang. Ustunlar avvalgidek: `sector`, `name`, `urls`. Yangi hisoblar darhol yig'iladi. Ro'yxatdan olib tashlangan hisobning tarixi saqlanadi, `accounts.csv` da `active = no` bo'ladi.

**Chiqarilgan havolalar.** Takror, ishlamaydigan yoki boshqa hisobga olib boradigan havolalar `config/chiqarilgan_havolalar.xlsx` da sababi bilan turadi. To'g'ri havolani topsangiz, qatorni tegishli ro'yxatga qo'shing.

**Logotip, sloganlar va havolalar.** `dashboard/agentlik.toml`: agentlik nomi, sayt, Telegram kanal va sloganlar ro'yxati. Logotip `dashboard/logo.svg`, brauzer belgisi `dashboard/belgi.svg`. Saqlasangiz (commit), sayt 1-2 daqiqada yangilanadi.

**Sohani dashboarddan yashirish.** `config/settings.toml` dagi `hidden_sectors`. Yashirilgan soha yig'ilaveradi, faqat ko'rsatilmaydi.

**Hozir ishga tushirish.** Actions → "Kunlik yig'ish" → **Run workflow**. Odatda faqat oldingi kun uchun olinmagan hisoblar yig'iladi; hammasini qayta yig'ish uchun `only_missing` belgisini olib tashlang.

**Kechikish.** GitHub jadvalni band paytlarda bir necha daqiqadan bir soatgacha kechiktirishi mumkin. Sana bundan o'zgarmaydi.

**Eski postlarni yig'ish.** Xuddi shu oynada `lookback_days` ga masalan `365` yozing. Bir marta qilish yetarli.

**Vaqtni o'zgartirish.** Boshlanish vaqti `collector/__main__.py` dagi `START`, uyg'onish vaqtlari `.github/workflows/collect.yml` dagi `cron` qatorlari. `cron` vaqti UTC'da yoziladi: Toshkent vaqtidan 5 soat ayiring.

**Xato bo'lsa.** Platforma to'xtab qolsa yoki hisoblarining 30 foizdan ko'pi texnik xato bersa, ishga tushirish qizil belgilanadi va GitHub sizga xat yuboradi. Sababi `data/runs.csv` da yoziladi.

## Kompyuterda ishga tushirish

```bash
pip install -r requirements.txt
python -m collector check                                     # ro'yxatlarni tekshirish
python -m collector collect --platforms telegram --limit 5    # sinov
python -m collector collect                                   # hammasi
python -m collector report                                    # Excel hisobot
```

Python 3.11 yoki yangiroq kerak. Kalitlar muhit o'zgaruvchilaridan olinadi (`YOUTUBE_API_KEY` va h.k.).

## Tuzilma

```
config/             Excel ro'yxatlar va settings.toml
collector/          dastur
  sources/          har platforma uchun alohida modul
  storage.py        CSV jadvallar
  marts.py          dashboard jadvali
  report.py         Excel hisobot
  dashboard.py      dashboard uchun ma'lumot tayyorlash
dashboard/          dashboard sahifasi (HTML, CSS, JavaScript)
data/               yig'ilgan ma'lumotlar (dastur o'zi yozadi)
tests/              testlar
```

## Muhim eslatmalar

- **Repo ochiq (public).** Yig'ilgan jadvallar va ro'yxatlarni hamma ko'radi. Kalit va tokenlarni hech qachon fayllarga yozmang, faqat GitHub Secrets'ga kiriting.
- Bo'sh katak "noma'lum" degani, `0` emas. Masalan, kanal reaksiyalarni yoqmagan bo'lsa, like'lar bo'sh turadi.
- Telegram ochiq sahifada katta sonlarni yaxlitlab ko'rsatadi (4.43K), izohlar sonini ko'rsatmaydi. Obunachilar soni aniq.
- Instagram va Facebook faqat rasmiy API orqali ishlaydi. Instagram login so'raydi, Facebook esa taxminan 10 ta sahifadan keyin login talab qiladi, Meta qoidalari ham ruxsatsiz avtomatik yig'ishni cheklaydi.
