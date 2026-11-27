# API ma'lumotnomasi

Bazaviy yo'l: `/api`. Barcha himoyalangan endpointlar `Authorization: Bearer <token>` talab qiladi.
Javoblar JSON; xatolar `{"detail": "..."}` ko'rinishida.

## Autentifikatsiya

| Metod | Yo'l | Tavsif |
|---|---|---|
| POST | `/auth/register` | Ro'yxatdan o'tish, token qaytaradi |
| POST | `/auth/login` | Login, token qaytaradi |
| GET | `/auth/me` | Joriy foydalanuvchi |
| POST | `/auth/dev-login` | Demo admin (faqat `DEV_AUTH_ENABLED=true`) |

Token javobi: `{"access_token": "...", "token_type": "bearer", "user": {...}}`.

## Tizim

| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/health` | Baza holati, versiya, siyosat |
| GET | `/providers` | Provayderlar va sozlanganlik |
| GET | `/providers/health` | Health yozuvlari |
| GET | `/credentials` | Foydalanuvchining kalitlari (faqat maskalangan) |
| PUT | `/credentials` | Kalitni shifrlab saqlash (`provider`, `key_name`, `value`, `note`) |
| DELETE | `/credentials/{id}` | Kalitni o'chirish |
| POST | `/credentials/{provider}/test` | Kalitni tekshirish (bepul so'rov) |
| GET | `/providers/custom` | Custom provayderlar (built-in + foydalanuvchi) |
| POST | `/providers/custom` | OpenAI-compatible provayder qo'shish |
| PATCH | `/providers/custom/{id}` | Custom provayderni yangilash |
| DELETE | `/providers/custom/{id}` | Custom provayderni o'chirish |
| POST | `/providers/custom/{id}/test` | Custom provayder ulanishini tekshirish |
| GET | `/usage/summary` | Foydalanish va xarajat |
| GET | `/settings/policy` | Moliyaviy siyosat snapshot |
| GET | `/notifications` | Bildirishnomalar |
| POST | `/notifications/{notification_id}/read` | O'qilgan deb belgilash |
| PATCH | `/providers/{name}/enabled` | Admin: provayderni yoqish/o'chirish (JSON `{"enabled": true}`) |
| GET | `/admin/overview` | Admin: umumiy ko'rsatkichlar |
| GET | `/admin/health` | Admin: ishlar va provayderlar holati |
| GET | `/admin/audit-logs` | Admin: audit jurnali |
| GET | `/admin/approvals` | Admin: tasdiq so'rovlari |
| POST | `/admin/approvals/{approval_id}/decide?status=approved` | Admin: tasdiqlash yoki rad etish (`approved` / `rejected`) |

## Loyihalar

| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/projects` | Loyihalar ro'yxati |
| POST | `/projects` | Yangi loyiha |
| GET | `/projects/{id}` | Loyiha tafsiloti (script, sahnalar, kadrlar, personajlar, timeline, aktivlar, bosqichlar) |
| PATCH | `/projects/{id}` | Sarlavha/tavsifni yangilash |
| DELETE | `/projects/{id}` | Loyihani o'chirish |
| POST | `/projects/{id}/start` | Ish oqimini boshlash |
| POST | `/projects/{id}/pause` | Ishni pauza qilish |
| POST | `/projects/{id}/resume` | To'xtagan ishni davom ettirish |
| POST | `/projects/{id}/cancel` | Ishni bekor qilish |
| POST | `/projects/{id}/steps/{stage}/retry` | Tanlangan bosqichdan qayta urinish |
| GET | `/projects/{id}/steps/{stage}` | Bitta bosqich holati |
| GET | `/projects/{id}/artifacts` | Barcha aktivlar |
| GET | `/projects/{id}/versions` | Versiyalar tarixi |
| GET | `/projects/{id}/events` | SSE progress oqimi |
| GET | `/projects/{id}/export` | Haqiqiy JSON manifest yuklab olish |
| GET | `/projects/{id}/notifications` | Loyiha bildirishnomalari |
| GET | `/projects/{id}/approvals` | Tasdiq so'rovlari |
| POST | `/projects/{id}/approvals` | Tasdiq so'rovi yaratish |
| POST | `/projects/{id}/assets` | Multipart fayl yuklash (`kind`, `file`) |
| PATCH | `/projects/{id}/timeline` | Timeline klipini tahrirlash |

### Loyiha yaratish

```json
{
  "title": "Marsga sayohat",
  "idea": "Qisqa ilmiy-fantastik film g'oyasi...",
  "language": "uz",
  "content_type": "short_film",
  "aspect_ratio": "16:9",
  "target_duration_seconds": 60
}
```

### Kalitlar

`PUT /api/credentials`:

```json
{"provider": "groq", "key_name": "api_key", "value": "gsk_...", "note": "asosiy"}
```

- `provider`: `groq`, `gemini`, `openrouter`, `cloudflare`.
- `key_name`: `api_key`; Cloudflare uchun `account_id` ham kerak.
- Javobda `value` yo'q, faqat `masked_value` (oxirgi 4 belgi).
- Kalit `SECRET_KEY` asosida shifrlanadi; boshqa foydalanuvchiga ko'rinmaydi.
- `POST /api/credentials/{provider}/test` — haqiqiy bepul so'rov yuboradi va natijani qaytaradi.

### Fayl yuklash

`POST /api/projects/{id}/assets` — `multipart/form-data`:

- `kind`: `image` | `video` | `audio`
- `file`: fayl

Cheklovlar: MIME allowlist, magic bytes tekshiruvi, `MAX_UPLOAD_BYTES` (sukut 20 MB). Xatolar:

- `413` — fayl juda katta
- `415` — MIME yoki imzo mos emas
- `422` — noto'g'ri `kind`

Javob: aktiv yozuvi, `mode=user_upload`.

### Timeline tahrirlash

`PATCH /api/projects/{id}/timeline`:

```json
{
  "clips": [
    {"scene_id": "uuid", "order": 0, "draft": true, "duration_seconds": 5}
  ]
}
```

`scene_id=null` bo'lgan klip faqat draft sifatida saqlanadi. Yangi `timeline` versiyasi yaratiladi.
Bu bosqichda video fayl render qilinmaydi.

### Manifest

`GET /api/projects/{id}/export` — `Content-Disposition: attachment` bilan JSON manifest. Manifest
loyiha, bosqichlar, aktivlar va timeline'ni o'z ichiga oladi. `render_ready` faqat tayyor video
aktivlar mavjud bo'lsa `true`. Bu video fayl emas.

### SSE

`GET /api/projects/{id}/events` — `text/event-stream`. Har 1.5 soniyada holat yuboriladi. Terminal
holatlar: `completed`, `failed`, `cancelled`. Token query parametrida ham qabul qilinadi.

## Ruxsatlar

- Loyiha endpointlari egasi yoki admin uchun.
- `/admin/*` faqat admin uchun.
- Begona loyihaga kirish `404` qaytaradi (ma'lumot oshkor qilinmaydi).

## Rate limiting

- `/auth/*`: 60 soniyada 15 so'rov.
- Boshqa API: 60 soniyada 240 so'rov.

Oshsa `429`. Frontend tushunarli xabar ko'rsatadi.

## Sana formati

Barcha vaqtlar ISO 8601 UTC (`...+00:00`).
