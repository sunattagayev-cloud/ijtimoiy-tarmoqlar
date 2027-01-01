# Ijtimoiy tarmoqlar monitoringi

Tashkilotlarning Telegram, YouTube, Instagram va Facebook'dagi faolligini **har kuni soat 21:37 da (Toshkent)** avtomatik yig'adi va shu repo'ning `data/` papkasiga yozadi. Kompyuteringiz yoqilgan bo'lishi shart emas: dastur GitHub serverida ishlaydi. Soat 23:17 da zaxira yig'ish bo'ladi, u faqat olinmay qolgan hisoblarni qayta so'raydi.

## Nimalar yig'iladi

| Platforma | Manba | Hisob bo'yicha | Har bir post bo'yicha | Kalit |
|---|---|---|---|---|
| Telegram | ochiq `t.me` sahifalari | obunachilar, rasm, video, fayl, havola soni | ko'rishlar, reaksiyalar (turi bilan), tur, matn, vaqt | kerak emas |
| YouTube | rasmiy API | obunachilar, videolar, jami ko'rishlar | ko'rishlar, like, izoh, davomiylik | `YOUTUBE_API_KEY` |
| Instagram | rasmiy Graph API | obunachilar, obunalar, postlar soni | like, izoh, ko'rishlar (Reels), tur, matn | `META_ACCESS_TOKEN`, `IG_USER_ID` |
| Facebook | ochiq sahifa yoki Graph API | obunachilar, sahifa like'lari | faqat Graph API bilan: reaksiyalar, izoh, ulashish | `FB_ACCESS_TOKEN` (ixtiyoriy) |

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

**Hozir ishga tushirish.** Actions → "Kunlik yig'ish" → **Run workflow**.

**Eski postlarni yig'ish.** Xuddi shu oynada `lookback_days` ga masalan `365` yozing. Bir marta qilish yetarli.

**Vaqtni o'zgartirish.** `.github/workflows/collect.yml` dagi `cron` qatori. Vaqt UTC'da yoziladi: Toshkent vaqtidan 5 soat ayiring. Ikkinchi `cron` o'zgarsa, fayl ichidagi `github.event.schedule` qiymatini ham almashtiring.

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
data/               yig'ilgan ma'lumotlar (dastur o'zi yozadi)
tests/              testlar
```

## Muhim eslatmalar

- **Repo ochiq (public).** Yig'ilgan jadvallar va ro'yxatlarni hamma ko'radi. Kalit va tokenlarni hech qachon fayllarga yozmang, faqat GitHub Secrets'ga kiriting.
- Bo'sh katak "noma'lum" degani, `0` emas. Masalan, kanal reaksiyalarni yoqmagan bo'lsa, like'lar bo'sh turadi.
- Telegram ochiq sahifada katta sonlarni yaxlitlab ko'rsatadi (4.43K), izohlar sonini ko'rsatmaydi. Obunachilar soni aniq.
- Meta qoidalari ruxsatsiz avtomatik yig'ishni cheklaydi. Shu sababli Instagram faqat rasmiy API orqali ishlaydi. Facebook'ning ochiq sahifa usuli login qilmaydi: ayrim sahifalarni Facebook faqat tizimga kirganlarga ko'rsatadi, ular `login_required` bo'lib qoladi. Bu usulni `config/settings.toml` dagi `public_pages = false` bilan o'chirish mumkin.
