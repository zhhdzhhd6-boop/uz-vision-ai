# UZ Vision AI arxitekturasi

## Umumiy ko'rinish

UZ Vision AI uch qatlamli bulutli ilova:

1. Brauzer mijozi (React + TypeScript + Vite + Tailwind).
2. FastAPI backend (REST + SSE).
3. Ma'lumotlar va media qatlami (SQLite/PostgreSQL, lokal media yoki S3-mos saqlash).

Lokal AI inference ishlatilmaydi. Barcha model chaqiruvlari serverdan tashqi bepul provayderlarga
yuboriladi.

```mermaid
graph TD
    UI["Brauzer UI"] --> API["FastAPI REST va SSE"]
    API --> DB["Ma'lumotlar bazasi"]
    API --> ORCH["Supreme Director orchestrator"]
    ORCH --> ROUTER["Provider Router"]
    ROUTER --> POLICY["Financial policy gate"]
    POLICY --> FREE["Bepul provayder adapterlari"]
    ROUTER --> OFFLINE["Offline deterministik shablonlar"]
    ORCH --> STORE["Media saqlash"]
    API --> STORE
```

## Backend modullari

- `app/main.py` — ilova, middleware, xavfsizlik sarlavhalari, rate limiting, health, statik mount.
- `app/config.py` — muhit sozlamalari va `policy_snapshot`.
- `app/security.py` — PBKDF2 parol xeshi, HMAC imzolangan tokenlar, autentifikatsiya dependency.
- `app/deps.py` — loyiha egaligi va admin tekshiruvi.
- `app/policy.py` — markaziy moliyaviy siyosat qulfi va xato klassifikatsiyasi.
- `app/providers/registry.py` — provayder registri, router, fallback, quota yozuvi.
- `app/providers/adapters.py` — real bepul API adapterlari.
- `app/providers/offline.py` — deterministik offline shablonlar.
- `app/director/orchestrator.py` — 11 bosqichli davom etuvchan ish oqimi.
- `app/routers/` — auth, projects, system API'lari.
- `app/services.py` — lokal media saqlash, audit va bildirishnomalar.

## Ish oqimi holatlari

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> running
    running --> completed
    running --> waiting_for_free_quota
    running --> paused
    running --> failed
    running --> cancelled
    waiting_for_free_quota --> running
    paused --> running
    failed --> running
```

Bosqichlar ketma-ketligi:

`BRIEF_ANALYSIS -> SCRIPT_GENERATION -> STORYBOARD_GENERATION -> CHARACTER_DESIGN -> SHOT_PLANNING
-> IMAGE_GENERATION -> VIDEO_GENERATION -> AUDIO_GENERATION -> VIDEO_EDITING -> QUALITY_CONTROL ->
FINAL_EXPORT`

Har bir bosqich `workflow_steps` jadvalida alohida holat, rejim, provayder, model, urinishlar va xato
maydonlari bilan saqlanadi. Bajarilgan bosqich qayta ishga tushirilmaydi; `retry` faqat tanlangan
bosqich va undan keyingilarni navbatga qo'yadi.

## Davom etuvchanlik

- Ish holati faqat bazada saqlanadi, xotirada emas.
- Server qayta ishga tushganda `recoverable_job_ids()` orqali tugallanmagan ishlar tiklanadi.
- Har bir bosqich natijasi `project_versions` jadvalida versiyalanadi.
- `scripts`, `storyboards`, `timelines`, `scenes`, `shots`, `characters`, `assets` alohida jadvallarda.

## Financial policy gate

Barcha provayder chaqiruvlari `check_provider_call()` orqali o'tadi. Qoidalar:

- `FREE_ONLY_MODE=true` bo'lsa faqat `cost_class=free` ruxsat etiladi.
- `verified_free` bo'lmagan tariflar bloklanadi.
- Pullik chaqiruvlar byudjetdan qat'i nazar bloklanadi; bu versiyada pullik adapter yo'q.
- `AUTO_PAID_FALLBACK=false` — bepul provayder tugasa pullikka o'tilmaydi.
- Bepul kvota tugasa ish `waiting_for_free_quota` holatiga o'tadi va progress saqlanadi.

## Provider router

- Matn, rasm, video va audio uchun alohida adapter ro'yxatlari.
- Har bir chaqiruvda tartib bo'yicha urinish, xatoni klassifikatsiya qilish va keyingi provayderga
  o'tish.
- `quota_exhausted`, `rate_limited`, `auth_error`, `timeout`, `provider_error` turlari.
- Barcha mos provayderlar ishlamasa, `ALLOW_OFFLINE_TEMPLATE=true` bo'lsa offline shablon ishlatiladi
  va rejim `offline_template` deb belgilanadi.
- Provayder javobi JSON sxemaga mos bo'lmasa, `offline_template_fallback` ishlatiladi va bu ham
  ochiq belgilanadi.

## Ma'lumotlar modeli

Asosiy jadvallar: `users`, `organizations`, `projects`, `project_members`, `production_jobs`,
`workflow_steps`, `agents`, `agent_runs`, `providers`, `models`, `provider_health`, `quota_records`,
`api_credentials`, `assets`, `scenes`, `shots`, `characters`, `scripts`, `storyboards`, `timelines`,
`render_jobs`, `approvals`, `audit_logs`, `notifications`, `project_versions`.

UUID asosiy kalitlar, indekslar va foreign key'lar qo'llaniladi. Media baza ichida saqlanmaydi;
`assets.uri` obyekt saqlash manzilini ko'rsatadi.

## Frontend tuzilishi

- `HashRouter` — statik hosting va oddiy preview uchun.
- Sahifalar: Dashboard, New Project, Workspace, Script, Storyboard, Characters, Image/Video/Audio
  Studio, Timeline, Render Queue, Assets, Providers, Usage, Settings, Security, History, Admin.
- `api.ts` — bearer token bilan REST klient, SSE parser, manifest yuklab olish.
- Progress uchun SSE `/api/projects/{id}/events`, uzilsa 4 soniyalik polling fallback.
- Har bir natija yonida `ModeBadge`: `REAL FREE API`, `DETERMINISTIK`, `OFFLINE SHABLON`.

## Media saqlash

Joriy versiyada `LocalStorage` ishlatiladi va fayllar `/media/...` orqali uzatiladi. S3-mos
konfiguratsiya maydonlari mavjud, ammo S3 adapteri hali ulanmagan. Ko'p instansiyali deployment uchun
obyekt saqlash adapterini qo'shish kerak.

## Kengaytirish nuqtalari

- Yangi provayder: `adapters.py` da adapter yozish va `seed_registry()` ga qo'shish.
- Yangi bosqich: `STAGES` ro'yxati, `_run_stage`, `_persist_stage` va `STAGE_LABELS`.
- Yangi media saqlash: `LocalStorage` bilan bir xil interfeysli adapter.
- Ko'p instansiyali rate limiting: xotiradagi bucket o'rniga Redis.
