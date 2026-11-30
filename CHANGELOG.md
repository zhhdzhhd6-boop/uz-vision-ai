# Changelog

Barcha muhim o'zgarishlar shu faylda qayd etiladi. Format: Keep a Changelog.

## [0.8.0] - 2026-11-30

### O'zgartirildi

- Media quvuri qayta ishlab chiqildi: har bir kadr uchun alohida rasm (avvalgi 3 tadan
  cheklov olib tashlandi, `MAX_IMAGES_PER_PROJECT` bilan boshqariladi, standart 24).
- Rasm promptlari endi syujet, kadr, uslub va personajlardan boyitib tuziladi
  (`app/director/media_planner.py`).
- Narratsiya har bir sahna bo'yicha segmentlanadi va audio davomiyligiga qarab
  sahna davomiyliklari taqsimlanadi.
- Video kliplar crossfade bilan birlashtiriladi; montaj oxirida video haqiqiy audio
  uzunligiga moslanadi (kesilmaydi, cho'ziladi yoki loop qilinadi).
- `SCRIPT_GENERATION` prompti kuchaytirildi: original senariy, sahnalar soni va
  davomiyligi, takrorlanmas mazmun talab qilinadi (idea matnini qaytarish emas).

### Qo'shildi

- Bitta provayderning bir nechta modeli bo'lsa, asosiy model ishlamasa keyingi
  modellar avtomatik sinaladi (`ProviderRouter._model_candidates`).

### Tuzatildi

- SQLite `WAL` va `busy_timeout` yoqildi — fon vazifalari bilan parallel yozuvda
  "database is locked" xatolari kamaydi.
- Testlar orasida fon vazifalari tugashi kutiladi (flaky testlar tuzatildi).

## [0.7.3] - 2026-11-30

### Qo'shildi

- `POST /api/providers/custom/{id}/refresh` — mavjud custom endpoint model ro'yxatini qayta
  tekshiradi va to'liq katalogni saqlaydi (eski bitta-model yozuvlari uchun).
- "API kalitlar" sahifasida custom provayder yonida "Modellar" tugmasi.

## [0.7.2] - 2026-11-30

### Qo'shildi

- Tayyor provayderlar (Groq, Gemini, OpenRouter, Cloudflare) uchun ham aniqlangan modellar
  ro'yxati saqlanadi va "API kalitlar" sahifasida `Asosiy model` sifatida tanlanadi.
- `PATCH /api/credentials/{provider}/model` — aniqlangan ro'yxatdan asosiy modelni tanlash.
- Tanlangan model `ProviderRouter` da tayyor adapter modelini almashtiradi.

### O'zgartirildi

- Custom provayder 500 tagacha modelni saqlaydi; model modalitysi har biri uchun alohida aniqlanadi.

## [0.7.1] - 2026-11-30

### Tuzatildi

- `GET /api/providers/custom` dagi `NameError` (aniqlanmagan `configured` o'zgaruvchisi) tuzatildi.
- Custom provayder endi aniqlanganda topilgan barcha modellarni saqlaydi (`models_json`) va
  ro'yxatda ko'rsatadi; avval faqat bitta model ko'rinardi.
- Custom provayder uchun modelni ro'yxatdan tanlash imkoniyati qo'shildi (asosiy model).
- Model o'zgarganda modality avtomatik qayta aniqlanadi.

### Qo'shildi

- Aniqlash natijasida modellar modality bo'yicha guruhlanadi (`models_by_modality`):
  matn/rasm/audio. Faqat matn bo'lmasa, rasm yoki audio model ham tanlanadi.

## [0.7.0] - 2026-11-30

### Qo'shildi

- Avtomatik provayder aniqlash: API URL va kalit kiritilganda tizim provayderni o'zi topadi.
- `POST /api/providers/auto-connect` — URL hosti bo'yicha tayyor provayder (Groq, Gemini,
  OpenRouter, Cloudflare) yoki generic OpenAI-mos endpoint ekanini aniqlaydi, `/models`
  orqali kalitni tekshiradi va mos modelni tanlaydi.
- Cloudflare Account ID'ni URL'dagi `/accounts/<id>/` qismidan avtomatik ajratib olish.
- API kalitlar sahifasida "Tezkor ulash" bloki: "Aniqlash va ulash" va "Faqat aniqlash".
- `backend/app/providers/detect.py` (normalizatsiya, model tasnifi, probe).

### O'zgartirildi

- `frontend/src/pages/Credentials.tsx`: aniqlash natijasi (provayder, model, kalit holati)
  ko'rsatiladi va qo'lda qo'shish formasi avtomatik to'ldiriladi.

## [0.6.0] - 2026-11-28

### Qo'shildi

- Deterministik video yig'ish: mavjud AI rasmlardan `ffmpeg` Ken Burns kliplari (`kenburns-v1`).
- Audio bosqichi: bepul `edge-tts` narratsiyasi (uz/ru/en/tr/kk), fallback jim audio.
- Montaj bosqichi: video va audioni `ffmpeg` bilan `final.mp4` ga birlashtirish.
- Sifat nazorati: `ffprobe` orqali davomiylik va fayl tekshiruvi.
- Yakuniy eksport: `final-manifest.json` va tayyor video havolasi.
- `backend/app/media_tools.py` va `LocalStorage.path_for()`.
- `Dockerfile.app` ga `ffmpeg` o'rnatish; `edge-tts` dependency.

### O'zgartirildi

- `VIDEO_GENERATION` endi bloklanmaydi: rasm bo'lsa deterministik video yig'iladi va
  `DETERMINISTIK` deb belgilanadi (AI video emas).
- `Audio`, `Montaj`, `Sifat nazorati`, `Yakuniy eksport` bosqichlari ishlaydi.

## [0.5.0] - 2026-11-27

### Qo'shildi

- MCP server (`mcp_server/`) — tashqi AI agentlar uchun 11 ta tool.
- Streamable HTTP transport, `/health` endpoint.
- `Dockerfile.mcp`, `docker-compose.yml` ga `mcp` servisi.
- Railway IaC (`.railway/railway.ts`) — Dockerfile builder, doimiy volume.
- `MCP.md` hujjati.

### O'zgartirildi

- Railway deploy: `Dockerfile` → `Dockerfile.app` (MCP alohida).
- GitHub: https://github.com/zhhdzhhd6-boop/uz-vision-ai
- MCP repo: https://github.com/zhhdzhhd6-boop/uzvision-mcp

## [0.4.0] - 2026-11-27

### Qo'shildi

- Cheklanmagan provayder qo'shish: `POST/GET/PATCH/DELETE /api/providers/custom[/{id}]`.
- OpenAI-compatible universal adapter (`/chat/completions`) istalgan endpoint uchun.
- Custom provayderlar `user_providers` jadvalida, kaliti shifrlangan holda saqlanadi.
- Custom provayderni yoqish/o'chirish va ulanishni tekshirish (`/test`).
- Frontend "API kalitlar" sahifasida custom provayder formasi va ro'yxati.
- Provayderlar sahifasida cheklanmagan qo'shish hamda kalit boshqaruviga havola.
- `PATCH /providers/{name}/enabled` endi JSON body (`{"enabled": bool}`) oladi.
- 4 yangi test: CRUD, izolyatsiya, URL validatsiya, router integratsiyasi.

### O'zgartirildi

- `GET /api/providers` built-in va custom provayderlarni birga qaytaradi.
- Hujjatlar: `PROVIDERS.md`, `API.md`, `README.md`.

## [0.3.0] - 2026-11-27

### Qo'shildi

- Brauzerdan API kaliti kiritish: "API kalitlar" sahifasi (`/credentials`) va
  `GET/PUT/DELETE /api/credentials`.
- Kalitlar `api_credentials` jadvalida Fernet bilan shifrlanib saqlanadi; API faqat
  maskalangan qiymatni qaytaradi.
- Kalitlar foydalanuvchi bo'yicha izolyatsiyalangan; provayder sozlamalari shu foydalanuvchining
  kalitini ustun qo'yadi.
- `POST /api/credentials/{provider}/test` — kalitni haqiqiy bepul so'rov bilan tekshirish.
- Cloudflare uchun `api_key` + `account_id` ikkala qiymatni saqlash.
- Kiritilgan kalitni o'chirish va audit jurnaliga yozish.
- SQLite uchun additiv migratsiya (`key_name`, `masked_value`, `note`, `updated_at`).
- 6 yangi test: shifrlash, izolyatsiya, Cloudflare, validatsiya, o'chirish, router ustunligi.

### O'zgartirildi

- Provayderlar sahifasi va Sozlamalar sahifasi kalitlarni brauzerdan kiritishga yo'naltiradi.
- Router foydalanuvchi kalitini server kalitidan ustun qo'yadi.
- `QuotaRecord` hisoblagichida `None` xatoligi tuzatildi.

## [0.2.0] - 2026-11-27

### Qo'shildi

- 17 ta frontend sahifa: Dashboard, New Project, Workspace, Script, Storyboard, Characters,
  Image/Video/Audio Studio, Timeline, Render Queue, Assets, Providers, Usage, Settings, Security,
  History, Admin.
- `PATCH /api/projects/{id}` — loyiha sarlavhasini yangilash.
- `POST /api/projects/{id}/assets` — xavfsiz multipart fayl yuklash (MIME allowlist, magic bytes,
  hajm chegarasi, traversal himoyasi).
- `PATCH /api/projects/{id}/timeline` — klip tartibi va davomiyligini qo'lda tahrirlash, yangi
  timeline versiyasi.
- `GET /api/projects/{id}/export` — haqiqiy JSON manifest yuklab olish (`render_ready` bilan).
- Assets sahifasida yuklash UI, Timeline sahifasida tahrirlash UI, Providers sahifasida admin
  yoqish/o'chirish.
- `PageHeader` va `ProjectSelect` komponentlari, URL `?project=` sinxronizatsiyasi.
- `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `DEPLOYMENT.md`, `PROVIDERS.md`, `API.md`.
- `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `backend/.env.example`.
- Testlar: `test_assets_export.py` — yuklash, timeline, manifest va ruxsatlar (jami 26 test).

### O'zgartirildi

- Workspace sarlavhasini joyida qayta nomlash va manifest tugmasi.
- New Project sahifasida "Qoralama saqlash" (ish oqimini boshlamasdan loyiha yaratish).
- Provayder toggle admin uchun ham ishlaydi.
- Rate limit testlari uchun avtomatik bucket tozalash.

### Ma'lum cheklovlar

- Video, audio va montaj provayderlari ulanmagan; bosqichlar ochiq xabar bilan to'xtaydi.
- S3 adapteri va Redis limiteri yo'q.
- Eksport JSON manifest, render qilingan video emas.

## [0.1.0] - 2026-11-26

### Qo'shildi

- FastAPI backend, SQLAlchemy modellari, SQLite, PBKDF2 + HMAC autentifikatsiya.
- Moliyaviy policy gate (`FREE_ONLY_MODE`, `DEFAULT_BUDGET_USD=0.0`, `AUTO_PAID_FALLBACK=false`).
- 11 bosqichli davom etuvchan orchestrator va SSE progress.
- Provayder registri, real bepul adapterlar va deterministik offline shablonlar.
- Demo loyiha "Marsga sayohat" (offline rejimda IMAGE_GENERATION da to'xtaydi).
- Asosiy frontend: login, dashboard, loyiha yaratish va workspace.
