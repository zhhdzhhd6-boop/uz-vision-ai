# Deployment qo'llanmasi

## Talablar

- Python 3.11+
- Node.js 20+ (faqat frontend build uchun)
- SQLite (sukut) yoki PostgreSQL
- Media uchun yoziladigan disk yoki S3-mos obyekt saqlash (kelajakda)

## Lokal development

```bash
# Python bog'liqliklari
pip3 install --break-system-packages -r backend/requirements.txt

# Frontend bog'liqliklari
cd frontend
npm install
cd ..

# Backend
cd backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Alohida terminal:

```bash
cd frontend
npm run dev
```

Frontend `http://localhost:5173`, backend `http://localhost:8001`. Vite `/api` va `/media` ni
proksilaydi.

## Production build (bitta port)

```bash
cd frontend
npm run build
cd ../backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 1
```

`frontend/dist` mavjud bo'lsa, backend uni `/` da statik uzatadi. SQLite bilan bir nechta worker
ishlatmang; PostgreSQLga o'ting yoki `--workers 1` qoldiring.

## Docker

```bash
# SECRET_KEY ni environment orqali bering
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose up --build -d
```

Konfiguratsiya `docker-compose.yml` da. Baza va media `./backend/data` ga bog'lanadi.

## Muhit o'zgaruvchilari

Majburiy production qiymatlari:

- `ENVIRONMENT=production`
- `SECRET_KEY=<uzun tasodifiy qiymat>`
- `DEV_AUTH_ENABLED=false`
- `FREE_ONLY_MODE=true`
- `DEFAULT_BUDGET_USD=0.0`

Provayder kalitlari ixtiyoriy: `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`,
`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.

To'liq ro'yxat: `backend/.env.example`.

## PostgreSQLga o'tish

```bash
# psycopg haydovchisini qo'shing
pip3 install --break-system-packages "psycopg[binary]"

# DATABASE_URL ni o'rnating
export DATABASE_URL="postgresql+psycopg://user:password@host:5432/uzvision"
```

Jadvallar ilova ishga tushganda `init_db()` orqali yaratiladi. Katta production uchun Alembic
migratsiyalarini qo'shish tavsiya etiladi.

## Reverse proxy va TLS

Nginx yoki Caddy orqasida ishlatish tavsiya etiladi. Muhim sozlamalar:

- `client_max_body_size 25m;` (20 MB upload + zaxira)
- `/api/` va `/media/` ni `127.0.0.1:8001` ga proksilash
- SSE uchun bufferingni o'chirish: `proxy_buffering off;`
- HTTPS majburiy, HSTS faqat TLS to'g'ri sozlanganidan keyin

Misol Nginx:

```nginx
server {
    listen 443 ssl;
    server_name example.com;
    client_max_body_size 25m;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_buffering off;
    }
}
```

## Health va monitoring

- `GET /api/health` — baza holati, versiya, siyosat snapshot.
- `GET /api/admin/health` — admin uchun faol/bloklangan ishlar va provayderlar.
- Audit jurnali: `GET /api/admin/audit-logs`.
- Loglar JSON formatida stdout'ga yoziladi; konteyner logini yig'ib boring.

## Zaxiralash

- SQLite: `backend/data/uzvision.db` va `backend/data/media/` ni birga zaxiralang.
- PostgreSQL: `pg_dump` va media bucket snapshot.
- `SECRET_KEY` ni xavfsiz saqlang; almashtirilsa barcha sessiyalar bekor bo'ladi.

## Free-tier bo'yicha eslatma

Ushbu loyiha hech qanday pullik resursni avtomatik yaratmaydi. Free-tier limitlar vaqt o'tishi bilan
o'zgaradi; deploy qilishdan oldin har bir provayderning rasmiy hujjatlarini tekshiring. Tasdiqlanmagan
yoki pullik xizmatlarni `FREE_ONLY_MODE=true` sharoitida yoqmang.

## Ko'p instansiyali deployment

Quyidagilarni alohida sozlang:

- PostgreSQL (umumiy baza)
- Redis (rate limiting va kelajakdagi navbat)
- S3-mos obyekt saqlash (media)
- Bir nechta backend instansiyasi orqasida load balancer

Joriy versiyada S3 adapteri va Redis limiteri mavjud emas; ularni qo'shmasdan gorizontal masshtablash
tavsiya etilmaydi.
