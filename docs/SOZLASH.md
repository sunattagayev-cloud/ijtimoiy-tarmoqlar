# Kalitlarni sozlash

Kalitlar faqat bitta joyga kiritiladi: repo sahifasi → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**. U yerga yozilgan qiymatni keyin hech kim, hatto siz ham o'qiy olmaysiz, faqat dastur ishlatadi.

## 1. YouTube

1. [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials) sahifasini oching.
2. **Create credentials → API key**. Kalit sozlamasida *API restrictions* → **YouTube Data API v3** ni tanlang.
3. Eski skript ichida ochiq yozilgan kalitni o'chiring (Delete): u fayl bilan birga tarqalgan bo'lishi mumkin.
4. GitHub'da `YOUTUBE_API_KEY` nomli secret yarating.

Kunlik sarf taxminan 230 birlik, bepul limit 10 000.

## 2. Instagram

Rasmiy API boshqa **professional** (Business yoki Creator) hisoblarning obunachilari, postlari, like va izohlarini beradi. Shaxsiy turdagi hisoblar `no_data` bo'lib qoladi.

Kerak bo'ladi:

- o'zingizning bitta Instagram professional hisobingiz, u Facebook sahifangizga ulangan;
- [developers.facebook.com](https://developers.facebook.com/apps/) da yaratilgan ilova.

Qadamlar:

1. Ilovaga **Instagram API with Facebook Login** ni qo'shing.
2. [Graph API Explorer](https://developers.facebook.com/tools/explorer/) da ilovani tanlab, shu ruxsatlar bilan token oling: `instagram_basic`, `instagram_manage_insights`, `pages_read_engagement`, `pages_show_list`. Sahifa Business Manager orqali berilgan bo'lsa, `ads_read` ham kerak.
3. O'z Instagram ID raqamingizni toping. Explorer'da so'rov:
   ```
   me/accounts?fields=name,instagram_business_account
   ```
   Javobdagi `instagram_business_account.id` qiymati `IG_USER_ID` bo'ladi.
4. Shu yerning o'zida tekshirib ko'ring:
   ```
   <IG_USER_ID>?fields=business_discovery.username(nbu.official){followers_count,media_count}
   ```
   Sonlar chiqsa, hammasi tayyor. Ruxsat xatosi chiqsa, Meta ilovangizdan App Review talab qilyapti.
5. Tokenni uzoq muddatliga almashtiring: [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/) → **Extend Access Token** (60 kun). Muddatsiz ishlashi uchun Business Manager'da **System User** tokeni yarating.
6. GitHub'da ikkita secret: `META_ACCESS_TOKEN` va `IG_USER_ID`.

Token muddati tugasa, kunlik yig'ish qizil bo'ladi va `data/runs.csv` da "Token yaroqsiz yoki muddati tugagan" yozuvi chiqadi.

Hujjat: [Business Discovery](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery).

## 3. Facebook (ixtiyoriy)

Kalitsiz holatda faqat obunachilar soni olinadi. Postlar, reaksiyalar, izohlar va ulashishlar uchun Meta ilovangizga **Page Public Content Access** ruxsatini berishi kerak. Buning uchun App Review va biznesni tasdiqlash (Business Verification) talab qilinadi, ya'ni yuridik shaxs hujjatlari kerak bo'ladi.

Ruxsat berilgach, System User tokenini `FB_ACCESS_TOKEN` nomli secret'ga kiriting. Dastur o'zi Graph API usuliga o'tadi.

Hujjat: [Page Public Content Access](https://developers.facebook.com/docs/features-reference/page-public-content-access).

## Tekshirish

Secret kiritgach: **Actions** → "Kunlik yig'ish" → **Run workflow**. Bir necha daqiqadan keyin natija jadvali shu sahifada ko'rinadi.
