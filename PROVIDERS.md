# Provayderlar

## Siyosat

- Faqat tasdiqlangan bepul tarifli provayderlar ishlatiladi.
- Har bir chaqiruv markaziy policy gate orqali o'tadi.
- Pullik yoki tasdiqlanmagan tariflar `FREE_ONLY_MODE=true` da bloklanadi.
- Bepul kvota tugasa ish to'xtaydi, progress saqlanadi va foydalanuvchiga xabar beriladi.
- Hech qanday provayder avtomatik pullik rejimga o'tmaydi.

## Ro'yxatga olingan adapterlar

| Provayder | Modallik | Model | Kalitlar | Holat |
|---|---|---|---|---|
| Groq | matn | `openai/gpt-oss-120b` | `GROQ_API_KEY` | `verified_free` |
| Google Gemini | matn | `gemini-3.8-flash` | `GEMINI_API_KEY` | `verified_free` |
| OpenRouter | matn | `meta-llama/llama-3.3-70b-instruct:free` | `OPENROUTER_API_KEY` | `verified_free` |
| Cloudflare Workers AI | matn | `@cf/meta/llama-3.1-8b-instruct-fp8-fast` | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | `verified_free` |
| Cloudflare Workers AI | rasm | `@cf/black-forest-labs/flux-1-schnell` | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | `verified_free` |

AI video generatsiyasi provayderi hali ulanmagan. Video bosqichi mavjud rasmlardan `ffmpeg`
yordamida deterministik Ken Burns harakati sifatida yig'iladi (`DETERMINISTIK`, AI video emas).
Narratsiya uchun bepul `edge-tts` ishlatiladi; u ishlamasa jim audio qo'shiladi. Montaj ham
`ffmpeg` bilan deterministik bajariladi.

## Muhim ogohlantirish

Free-tier shartlari, model identifikatorlari va limitlar vaqt o'tishi bilan o'zgarishi mumkin.
Deploy qilishdan oldin har bir provayderning rasmiy hujjatlarini tekshiring. Agar tarif yoki
ruxsatlar tasdiqlanmasa, provayder `unverified` deb belgilanishi va o'chirilishi kerak.

## Router qanday ishlaydi

1. Bosqich uchun mos modallikdagi adapterlar ro'yxati olinadi.
2. Har bir adapter `check_provider_call()` orqali tekshiriladi.
3. Birinchi mos provayderga so'rov yuboriladi.
4. Xato klassifikatsiya qilinadi:
   - `quota_exhausted` — qayta urinilmaydi, keyingi provayderga o'tiladi.
   - `rate_limited` — cheklangan qayta urinish.
   - `auth_error` — kalit muammosi, provayder o'tkazib yuboriladi.
   - `timeout` / `provider_error` — siyosatga muvofiq qayta urinish.
5. Barcha mos provayderlar ishlamasa va `ALLOW_OFFLINE_TEMPLATE=true` bo'lsa, offline shablon
   ishlatiladi va `mode=offline_template` deb belgilanadi.
6. Javob JSON sxemaga mos bo'lmasa, `offline_template_fallback` ishlatiladi va bu ham ochiq
   ko'rsatiladi.

## Provayder qo'shish

1. `backend/app/providers/adapters.py` da adapter yozing:
   - `name`, `model`, `configured`, `mode`
   - `async generate_json()` yoki `async generate_image()`
   - Xatolarni `ProviderError` bilan bering (`error_class`).
2. `backend/app/providers/registry.py` da `seed_registry()` ga provayder va model yozuvlarini qo'shing.
3. `ProviderRouter` da adapter ro'yxatiga qo'shing.
4. Free-tier holatini rasmiy hujjat asosida `verified_free` yoki `unverified` qilib belgilang.
5. Testda mock adapter bilan fallback va bloklashni tekshiring.
6. Hujjatlarga model ID, limitlar va cheklovlarni yozing.

## Cheklanmagan provayder qo'shish

Provayderlar soni cheklangan emas. Brauzerdan "API kalitlar" sahifasida yoki
`POST /api/providers/custom` orqali o'zingizning OpenAI-compatible provayderingizni qo'shishingiz mumkin:

```json
{
  "name": "my-free-llm",
  "display_name": "My Free LLM",
  "base_url": "https://llm.example.com/v1",
  "model": "llama-3.1-8b-instruct",
  "modality": "text",
  "api_key": "sk-...",
  "note": "free tier"
}
```

- `base_url` `http(s)` bilan boshlanishi kerak; tizim `/chat/completions` ga yuboradi.
- Kalit shifrlanib saqlanadi; javobda faqat `configured=true/false` ko'rinadi.
- Model `free` deb belgilanadi, lekin markaziy policy gate baribir tekshiradi.
- `GET /api/providers` ro'yxatga custom provayderlarni ham qo'shadi (`category=custom`).
- `PATCH /api/providers/custom/{id}`, `DELETE /api/providers/custom/{id}`,
  `POST /api/providers/custom/{id}/test` mavjud.
- Custom provayderlar shu foydalanuvchiga tegishli; boshqalar ko'rmaydi.

## Kalitlarni saqlash

Ikki yo'l mavjud:

1. **Server muhiti** — `GROQ_API_KEY`, `GEMINI_API_KEY` va h.k.
2. **Brauzerdan kiritish** — "API kalitlar" sahifasi yoki `PUT /api/credentials`.

Foydalanuvchi kaliti `api_credentials` jadvalida shifrlanib saqlanadi va shu foydalanuvchining
so'rovlarida ishlatiladi. Server kaliti bo'lsa, foydalanuvchi kaliti ustun turadi. Kalit qiymatlari
hech qachon API javobiga, logga yoki frontendga chiqmaydi; faqat oxirgi 4 belgi ko'rsatiladi.

Cloudflare uchun ikkita qiymat kerak: `api_key` (token) va `account_id`. Ikkalasi kiritilgandan
keyin `cloudflare` provayderi "SOZLANGAN" bo'ladi.

## Health va kvota

- `GET /api/providers` — registr va sozlanganlik holati.
- `GET /api/providers/health` — saqlangan health yozuvlari.
- `GET /api/usage/summary` — so'rovlar, xatolar va xarajat.
- `quota_records` jadvali provayder bo'yicha iste'molni saqlaydi.

Joriy versiyada davriy health probe yo'q; health yozuvlari mavjud bo'lsa ko'rsatiladi.

## Avtomatik provayder aniqlash

URL hosti bo'yicha tizim provayderni o'zi aniqlaydi va `/models` orqali kalitni tekshiradi.

`POST /api/providers/auto-connect`

```json
{ "base_url": "https://api.deepseek.com/v1", "api_key": "sk-...", "save": true }
```

- Tayyor host (Groq, Gemini, OpenRouter, Cloudflare) aniqlansa, kalit `api_credentials` ga saqlanadi.
- Boshqa OpenAI-mos endpoint bo'lsa, `custom-<host>-<hash>` nomi bilan custom provayder qo'shiladi.
- Cloudflare uchun `account_id` URL'dagi `/accounts/<id>/` qismidan ajratib olinadi; bo'lmasa
  javobda `requires: ["account_id"]` qaytadi va kalit saqlanmaydi.
- Kalit rad etilsa (401/403) hech narsa saqlanmaydi; javobda `key_valid=false` bo'ladi.
- Kalit qiymati hech qachon javobga yoki logga chiqmaydi.

Aniqlash natijasi `models_by_modality` maydonida matn/rasm/audio bo'yicha guruhlanadi. Custom
provayder topilgan barcha modellarni saqlaydi va "API kalitlar" sahifasida asosiy modelni
ro'yxatdan tanlash mumkin.

Aniqlangan modellar tayyor provayderlar uchun ham saqlanadi. "API kalitlar" sahifasida
`Asosiy model` ro'yxatidan tanlash mumkin (`PATCH /api/credentials/{provider}/model`); tanlangan
model `ProviderRouter` da adapter modelini almashtiradi.
