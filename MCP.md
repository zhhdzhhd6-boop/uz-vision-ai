# MCP server

UZ Vision AI'ni tashqi AI agentlar (Claude Desktop, Cursor, Cline va boshqa MCP-mos agentlar)
uchun tool sifatida ochadi.

## Endpoint

- MCP: `https://uzvision-mcp2-production.up.railway.app/mcp` (streamable HTTP)
- Health: `https://uzvision-mcp2-production.up.railway.app/health`

## Setup (Claude Desktop / Cursor)

```json
{
  "mcpServers": {
    "uz-vision-ai": {
      "url": "https://uzvision-mcp2-production.up.railway.app/mcp",
      "headers": {
        "Authorization": "Bearer <UZVISION_TOKEN>"
      }
    }
  }
}
```

Token — UZ Vision AI foydalanuvchisining API tokeni. Uni `/api/auth/login` orqali oling.

## Tool'lar

| Tool | Vazifasi |
|---|---|
| `list_projects` | Loyihalar ro'yxati |
| `create_project` | Yangi loyiha yaratish |
| `project_status` | Loyiha va bosqichlar holati |
| `start_project` | Ish oqimini boshlash |
| `pause_project` | Pauza |
| `resume_project` | Davom ettirish |
| `cancel_project` | Bekor qilish |
| `retry_stage` | Bosqichni qayta urinish |
| `list_providers` | Bepul provayderlar |
| `usage_summary` | Kvota va siyosat |
| `export_manifest` | JSON manifest |

## Xavfsizlik

- MCP server bazaga to'g'ridan-to'g'ri tegmaydi — REST API orqali ishlaydi.
- Barcha autentifikatsiya va moliyaviy siyosat tekshiruvlari meros bo'ladi.
- Token muhit o'zgaruvchisida (`UZVISION_TOKEN`), repoda emas.

## Lokal ishga tushirish

```bash
pip install -r requirements.txt
export UZVISION_API_URL=http://127.0.0.1:8001
export UZVISION_TOKEN=<token>
python -m mcp_server.server
```