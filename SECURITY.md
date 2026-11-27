# UZ Vision AI xavfsizlik siyosati

## Autentifikatsiya

- Parollar PBKDF2-HMAC-SHA256, 260 000 iteratsiya va tasodifiy salt bilan xeshlanadi.
- Sessiya tokeni HMAC-SHA256 bilan imzolanadi; `sub`, `iat`, `exp` maydonlarini saqlaydi.
- Token muddati `TOKEN_TTL_MINUTES` (sukut: 7 kun).
- `Authorization: Bearer <token>` talab qilinadi. 401 javobida frontend tokenni tozalaydi.
- `DEV_AUTH_ENABLED=true` faqat development uchun demo admin yaratadi. Production'da `false`.

## Kalitlar

- Server kalitlari faqat muhit o'zgaruvchilaridan o'qiladi.
- Foydalanuvchi kiritgan kalitlar `api_credentials` jadvalida Fernet (AES128-CBC + HMAC)
  bilan shifrlanib saqlanadi. Shifrlash kaliti `CREDENTIAL_ENCRYPTION_KEY` yoki `SECRET_KEY`
  asosida olinadi.
- Kalitlar API javoblarida, frontend bundle'ida, loglarda yoki audit yozuvlarida chiqmaydi.
  API faqat `masked_value` (oxirgi 4 belgi) qaytaradi.
- Kalitlar foydalanuvchi bo'yicha izolyatsiyalangan; boshqa foydalanuvchi 404 oladi.
- Custom provayderlar ham shu foydalanuvchiga tegishli va kaliti shifrlanadi.
- `SECRET_KEY` production'da albatta almashtiriladi. Uni almashtirish saqlangan kalitlarni
  tiklab bo'lmaydigan qiladi.
- `backend/.env.example` faqat bo'sh joy egallovchi qiymatlarni saqlaydi.
- `.env`, `backend/data`, `node_modules`, `dist` git'ga qo'shilmaydi.

## Moliyaviy xavfsizlik

- `FREE_ONLY_MODE=true` — faqat bepul tariflar.
- `PAID_API_REQUIRES_APPROVAL=true` — pullik chaqiruvlar tasdiqsiz mumkin emas.
- `AUTO_PAID_FALLBACK=false` — bepul provayder tugasa avtomatik pullikka o'tilmaydi.
- `NO_UNAUTHORIZED_BILLING=true` — ruxsatsiz hisob-kitob bloklanadi.
- `DEFAULT_BUDGET_USD=0.0` — sukut bo'yicha ruxsat etilgan xarajat nol.
- Ushbu qiymatlar faqat server konfiguratsiyasi orqali o'zgartiriladi; brauzer ularni o'zgartira
  olmaydi.
- Tasdiq so'rovi yozib olinadi, lekin bu versiyada pullik bajarish adapteri yo'q; tasdiq to'lovga
  olib kelmaydi.

## Ruxsatlar

- Foydalanuvchi faqat o'z loyihalariga kira oladi.
- Administrator barcha loyihalarni ko'ra oladi.
- Admin endpointlari `require_admin` bilan himoyalangan.
- Loyiha egaligi har bir loyiha endpointida `get_project` dependency orqali tekshiriladi.

## Rate limiting

`main.py` da IP bo'yicha oynali limit:

- `/api/auth/*` — 60 soniyada 15 so'rov.
- Boshqa API — 60 soniyada 240 so'rov.
- Limit oshsa 429 va tushunarli xabar qaytadi.

Bu limiter jarayon xotirasida ishlaydi. Ko'p instansiyali deployment uchun Redis yoki API gateway
darajasidagi limiter tavsiya etiladi.

## Fayl yuklash xavfsizligi

- `kind` faqat `image`, `video`, `audio`.
- MIME allowlist har bir tur uchun qat'iy.
- Fayl hajmi `MAX_UPLOAD_BYTES` (sukut: 20 MB) bilan cheklanadi.
- Fayl imzosi (magic bytes) MIME turiga mosligi tekshiriladi.
- Fayl nomi `safe_filename()` bilan tozalanadi; yo'l traversal (`../`) bloklanadi.
- Yuklangan fayl `mode=user_upload` bilan belgilanadi va AI natijasi deb ko'rsatilmaydi.

## SSRF va command injection

- Foydalanuvchi kiritgan URL bo'yicha ixtiyoriy fetch yo'q.
- Provayder bazaviy URL'lari kodda qat'iy belgilangan.
- Tashqi hujjatlar va model javoblari ishonchsiz ma'lumot deb qaraladi.
- `subprocess` yoki shell orqali foydalanuvchi kiritmasi bajarilmaydi.

## HTTP sarlavhalari

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- CORS faqat `CORS_ORIGINS` ro'yxatidagi manbalarga ruxsat beradi.

## Audit va bildirishnomalar

Muhim amallar `audit_logs` ga yoziladi: loyiha yaratish/o'chirish, ishga tushirish, qayta urinish,
fayl yuklash, timeline tahrirlash, tasdiq qarorlari. Foydalanuvchiga `notifications` orqali xabar
beriladi.

## Ma'lum cheklovlar

- `api_credentials` jadvali foydalanuvchi kalitlarini shifrlab saqlaydi; kalit qiymatlari
  hech qachon ochiq qaytmaydi.
- S3 adapteri mavjud emas; media lokal diskda saqlanadi.
- Rate limiter bitta jarayon doirasida ishlaydi.
- SQLite uchun kichik additiv migratsiya `init_db()` ichida; production uchun Alembic tavsiya etiladi.
