# UZ Vision AI

To'liq bulutda ishlaydigan avtonom AI kinostudiya platformasi. Foydalanuvchi faqat brauzerdan
foydalanadi; lokal AI model, Ollama, LM Studio, ComfyUI yoki GPU talab qilinmaydi.

Platforma g'oyani brif, ssenariy, storyboard, personajlar va kadr rejasiga aylantiradi, so'ngra
bepul bulut provayderlari orqali rasm generatsiya qiladi. Rasmlardan deterministik harakatli video
(Ken Burns) yig'iladi, narratsiya bepul `edge-tts` bilan sintezlanadi va `ffmpeg` yordamida montaj
qilinadi. Bu AI video generatsiyasi emas va interfeysda `DETERMINISTIK` deb belgilanadi. Bepul
provayder bo'lmasa, vazifa halol xabar bilan to'xtaydi va progress saqlanadi.

## Asosiy tamoyillar

- **100% bulutli**: barcha AI ishlari server yoki tashqi bepul API'da bajariladi.
- **Faqat bepul**: `FREE_ONLY_MODE=true`, sukut bo'yicha byudjet `$0.00`.
- **Halol rejim belgisi**: har bir natija `REAL FREE API`, `DETERMINISTIK` yoki `OFFLINE SHABLON`
  sifatida belgilanadi. Offline shablon hech qachon real AI mahsuli sifatida ko'rsatilmaydi.
- **Moliyaviy qulf**: pullik chaqiruvlar backend darajasida rad etiladi; brauzer byudjetni oshira
  olmaydi.
- **Maxfiylik**: provayder kalitlari faqat server muhitida saqlanadi va API javoblariga chiqmaydi.
- **Davom etuvchanlik**: ish oqimi bosqichlari bazada saqlanadi; server qayta ishga tushsa ham
  bajarilgan bosqichlar takrorlanmaydi.

## Arxitektura

```mermaid
graph LR
    A["Brauzer (React + TypeScript)"] --> B["FastAPI backend"]
    B --> C["SQLite / PostgreSQL"]
    B --> D["Bepul provayderlar (Groq, Gemini, OpenRouter, Cloudflare)"]
    B --> E["Offline deterministik shablonlar"]
    B --> F["Media saqlash (/media)"]
```

- `backend/` — FastAPI, SQLAlchemy, policy gate, director orchestrator, provayder adapterlari.
- `frontend/` — React 18, TypeScript, Vite, TailwindCSS.
- `backend/data/` — SQLite bazasi va media fayllar (git'ga qo'shilmaydi).

## Ish oqimi (11 bosqich)

1. `BRIEF_ANALYSIS` — brif tahlili
2. `SCRIPT_GENERATION` — ssenariy
3. `STORYBOARD_GENERATION` — storyboard
4. `CHARACTER_DESIGN` — personajlar
5. `SHOT_PLANNING` — kadr rejasi (deterministik)
6. `IMAGE_GENERATION` — rasm generatsiyasi (bepul rasm provayderi kerak)
7. `VIDEO_GENERATION` — rasmlardan deterministik Ken Burns video (`ffmpeg`, AI video emas)
8. `AUDIO_GENERATION` — bepul `edge-tts` narratsiya (muvaffaqiyatsiz bo'lsa jim audio)
9. `VIDEO_EDITING` — `ffmpeg` bilan video va audio montaji
10. `QUALITY_CONTROL` — sifat nazorati
11. `FINAL_EXPORT` — yakuniy eksport

## Tez ishga tushirish (development)

Talablar: Python 3.11+, Node.js 20+.

```bash
# Backend bog'liqliklari
pip3 install --break-system-packages -r backend/requirements.txt

# Frontend bog'liqliklari
cd frontend
npm install
cd ..

# Backend (8001-port)
cd backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Alohida terminalda frontend dev serverni ishga tushiring:

```bash
cd frontend
npm run dev
```

Brauzerda `http://localhost:5173` ni oching. Vite `/api` va `/media` so'rovlarini `127.0.0.1:8001`
ga proksi qiladi.

### Demo hisob

`DEV_AUTH_ENABLED=true` bo'lganda login sahifasidagi demo tugmasi orqali
`director@uzvision.local` administrator hisobiga kirish mumkin. Production'da bu funksiyani
o'chiring: `DEV_AUTH_ENABLED=false`.

## Production build (bitta port)

Frontend `dist` papkasi backend tomonidan statik tarzda uzatiladi:

```bash
cd frontend
npm run build
cd ../backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Ilova `http://localhost:8001` da ochiladi.

## Docker

```bash
# SECRET_KEY ni o'zingiz belgilang
docker compose up --build
```

Ilova `http://localhost:8001` da ishlaydi. Baza va media `./backend/data` ga bog'lanadi.

## Muhit o'zgaruvchilari

To'liq namuna: `backend/.env.example`.

| O'zgaruvchi | Sukut qiymat | Tavsif |
|---|---|---|
| `ENVIRONMENT` | `development` | Muhit nomi |
| `SECRET_KEY` | dev qiymat | Token imzolash kaliti; production'da majburiy o'zgartiriladi |
| `DATABASE_URL` | SQLite | SQLAlchemy ulanish satri |
| `DEV_AUTH_ENABLED` | `true` | Demo login; production'da `false` |
| `FREE_ONLY_MODE` | `true` | Faqat bepul tariflar |
| `PAID_API_REQUIRES_APPROVAL` | `true` | Pullik API tasdiq talab qiladi |
| `AUTO_PAID_FALLBACK` | `false` | Pullikka avtomatik o'tish taqiqlangan |
| `NO_UNAUTHORIZED_BILLING` | `true` | Ruxsatsiz hisob-kitobni bloklaydi |
| `DEFAULT_BUDGET_USD` | `0.0` | Ruxsat etilgan byudjet |
| `ALLOW_OFFLINE_TEMPLATE` | `true` | Kalit bo'lmasa shablon ishlaydi |
| `GROQ_API_KEY` | bo'sh | Groq bepul matn API kaliti |
| `GEMINI_API_KEY` | bo'sh | Google Gemini bepul API kaliti |
| `OPENROUTER_API_KEY` | bo'sh | OpenRouter bepul model kaliti |
| `CLOUDFLARE_API_TOKEN` | bo'sh | Cloudflare Workers AI tokeni |
| `CLOUDFLARE_ACCOUNT_ID` | bo'sh | Cloudflare account ID |
| `CORS_ORIGINS` | localhost | Ruxsat etilgan CORS manbalari |
| `USER_CREDENTIALS_ENABLED` | `true` | Brauzerdan kalit kiritishga ruxsat |
| `CREDENTIAL_ENCRYPTION_KEY` | bo'sh | Kalitlarni shifrlash kaliti (bo'sh bo'lsa `SECRET_KEY`) |

Kalitlar hech qachon brauzerga, API javoblariga yoki loglarga chiqarilmaydi. Foydalanuvchi
kalitini "API kalitlar" sahifasida kiritishi mumkin; u shifrlanib saqlanadi va faqat shu
foydalanuvchining so'rovlarida ishlatiladi.

## Bepul provayderlar

| Provayder | Modallik | Model |
|---|---|---|
| Groq | matn | `openai/gpt-oss-120b` |
| Google Gemini | matn | `gemini-3.8-flash` |
| OpenRouter | matn | `meta-llama/llama-3.3-70b-instruct:free` |
| Cloudflare Workers AI | matn | `@cf/meta/llama-3.1-8b-instruct-fp8-fast` |
| Cloudflare Workers AI | rasm | `@cf/black-forest-labs/flux-1-schnell` |

Barchasi `verified_free` deb belgilangan. Tasdiqlanmagan yoki pullik tariflar policy gate
tomonidan bloklanadi.

Provayderlar soni cheklangan emas: "API kalitlar" sahifasida o'zingizning OpenAI-compatible
provayderingizni (base URL + model + kalit) qo'shishingiz mumkin. Custom provayder modeli `free`
deb belgilanadi va markaziy policy gate tomonidan tekshiriladi.

## API qisqacha

- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/dev-login`, `GET /api/auth/me`
- `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`
- `POST /api/projects/{id}/start|pause|resume|cancel`
- `POST /api/projects/{id}/steps/{stage}/retry`, `GET /api/projects/{id}/steps/{stage}`
- `GET /api/projects/{id}/artifacts`, `GET /api/projects/{id}/versions`
- `GET /api/projects/{id}/events` (SSE progress)
- `POST /api/projects/{id}/assets` (fayl yuklash), `PATCH /api/projects/{id}/timeline`
- `GET /api/projects/{id}/export` (JSON manifest)
- `GET/POST /api/projects/{id}/approvals`, `GET /api/projects/{id}/notifications`
- `GET /api/providers`, `GET /api/providers/health`, `PATCH /api/providers/{name}/enabled`
- `GET/POST/PATCH/DELETE /api/providers/custom[/{id}]`, `POST /api/providers/custom/{id}/test`
- `GET/PUT/DELETE /api/credentials`, `POST /api/credentials/{provider}/test`
- `GET /api/usage/summary`, `GET /api/settings/policy`
- `GET /api/notifications`, `POST /api/notifications/{id}/read`
- `GET /api/admin/overview|health|audit-logs|approvals`
- `POST /api/admin/approvals/{id}/decide?status=approved|rejected`

To'liq ma'lumot: `API.md`.

## Hujjatlar

- `ARCHITECTURE.md` — tizim arxitekturasi va ma'lumotlar modeli.
- `SECURITY.md` — autentifikatsiya, moliyaviy qulf, yuklash xavfsizligi.
- `DEPLOYMENT.md` — development, Docker, PostgreSQL, reverse proxy.
- `PROVIDERS.md` — bepul provayderlar va yangi adapter qo'shish.
- `API.md` — endpointlar va misollar.
- `MCP.md` — tashqi AI agentlar uchun MCP server.
- `CHANGELOG.md` — versiyalar tarixi.

## Testlar

```bash
cd backend
python3 -m pytest -q
```

Testlar policy gate, autentifikatsiya xavfsizligi, ish oqimi, provayder fallback, fayl yuklash,
timeline tahrirlash, manifest eksporti, media yordamchilari va API kalitlarini qamrab oladi
(40 test).

## Ma'lum cheklovlar

- AI video provideri hali ulanmagan. Video bosqichi tayyor rasmlardan deterministik Ken Burns
  harakati sifatida yig'iladi va `DETERMINISTIK` deb belgilanadi — bu AI video emas.
- Narratsiya `edge-tts` bepul xizmatiga bog'liq; xizmat ishlamasa, matn saqlanadi va jim audio
  qo'shiladi.
- Tasdiqlangan pullik chaqiruv uchun adapter yo'q; tasdiq yozib olinadi, lekin to'lovga olib
  kelmaydi.
- S3 adapteri uchun konfiguratsiya maydonlari mavjud, ammo joriy versiyada lokal media saqlash
  ishlatiladi.
- Offline shablon faqat rejalashtirish bosqichlarida ishlaydi va har doim belgilanadi.

## Loyiha tuzilishi

```
backend/
  app/
    director/      # orchestrator, promptlar
    providers/     # registry, adapterlar, offline shablonlar
    routers/       # auth, projects, system
    policy.py      # moliyaviy siyosat qulfi
    main.py        # FastAPI entrypoint
  tests/
frontend/
  src/
    pages/         # Dashboard, Workspace, Studios, Timeline, Admin va boshqalar
    components/    # Layout, Status, ProjectSelect va boshqalar
    api.ts         # API klient va SSE
```
