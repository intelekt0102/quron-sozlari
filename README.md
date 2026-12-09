# Qur'on so'zlari — audio ro'yxati (Railway)

Kitobdagi 12 214 so'z: kitobdan kesilgan rasm, Qur'ondagi joyi va quranwbw audio.
Tuzatishlar serverdagi SQLite bazasida saqlanadi va har qanday qurilmadan ko'rinadi.

## Tarkibi

| Fayl | Vazifasi |
|---|---|
| `server.py` | Sahifani beradi va tuzatishlarni saqlaydi (faqat Python, paket kerak emas) |
| `public/index.html` | Sahifaning o'zi |
| `public/data.json` | 12 214 so'zning ma'lumoti |
| `public/s/*.jpg` | Kitobdan kesilgan so'z rasmlari |
| `railway.json` | Railway uchun ishga tushirish sozlamasi |

## Railway'ga joylash

1. **GitHub'ga yuklang.** Yangi repozitoriy oching va shu papkadagi hamma narsani yuklang
   (`public` papkasi bilan birga). Brauzer orqali yuklasangiz, "Add file → Upload files".
2. **Railway'da loyiha oching.** New Project → Deploy from GitHub repo → shu repozitoriyni tanlang.
3. **Volume qo'shing (muhim!).** Servis ustida o'ng tugma → Attach Volume, Mount path: `/data`.
   Volume bo'lmasa, har qayta joylashda tuzatishlar o'chib ketadi.
4. **Parol o'rnating.** Servis → Variables → `EDIT_TOKEN` = o'zingiz o'ylagan uzun parol.
   Parolsiz sahifa faqat o'qish uchun ishlaydi.
5. **Manzil oling.** Settings → Networking → Generate Domain.

Joylangach, sahifa pastidagi "Tahrirlash paroli" maydoniga `EDIT_TOKEN` ni kiriting va
"Saqlash va tekshirish" ni bosing. Parol shu brauzerda eslab qolinadi.

## Qanday ishlaydi

- So'z yoki audio joyini tuzatsangiz, taxminan 1 soniyada serverga yuboriladi
  ("✓ serverga saqlandi" yozuvi chiqadi).
- Internet uzilsa, tuzatish brauzerda kutib turadi va aloqa tiklanganda yuboriladi.
- Parolni bilmagan odam sahifani ko'radi, tinglaydi, lekin tuzata olmaydi.
- Har bir o'zgarish `history` jadvaliga ham yoziladi; oxirgi 500 tasini
  `/api/history` manzilidan ko'rish mumkin (`X-Edit-Token` sarlavhasi bilan).
- Eski brauzer zaxirasini (`quron_sozlari_tuzatishlar.json`) sahifadagi
  "Zaxiradan tiklash" tugmasi bilan serverga o'tkazish mumkin.

## Sahifani yangilash

Yangi `data.json` yoki rasmlar kelsa, ularni repozitoriyda almashtiring. Railway o'zi qayta joylaydi,
tuzatishlar Volume'dagi bazada saqlanib qoladi. Tuzatishlar kalit sifatida
"kitob sahifasi-tartib raqami"dan foydalanadi, shuning uchun yangi versiyaga ham o'tadi.

## Manbalar

Kitob skanerlari (OCR), Quranic Arabic Corpus (corpus.quran.com), audio — audios.quranwbw.com.
