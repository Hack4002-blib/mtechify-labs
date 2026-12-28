# MTechify Labs — Studio Website, Smart Chatbot & Admin Command Center (v3.0)

Modern Obsidian & Amber Gold digital agency platform for **MTechify Labs** (founded by Mubashir Shaikh — Hyderabad, Sindh, Pakistan).

## Architecture
- **Frontend (`frontend/`)**: Responsive dark-glass studio website with dynamic services, multi-service PKR pricing tabs (Graphic Design, Video Editing, Social Media Marketing, Web Development, Smart ERP), filterable real-client portfolio with lightbox, approved client reviews, careers portal, and **MT Assistant v3** context-aware chatbot.
- **Backend (`backend/`)**: FastAPI + SQLAlchemy 2.0 API (`app.py`, `database.py`, `security.py`, `chatbot.py`, `models.py`, `analytics.py`) compatible with Supabase PostgreSQL and local SQLite.
- **Admin Command Center (`/admin`)**: Hardened Bearer-token authenticated dashboard to toggle services live/coming-soon, manage pricing packages, moderate reviews, track contacts/leads/careers, inspect chatbot logs & unanswered queries, export CSVs, and monitor security audit logs.

## Local Development

```bash
cd backend
pip install -r requirements.txt
# Optional: test locally with SQLite instead of production Postgres
# PowerShell: $env:MTECHIFY_USE_SQLITE="1"; uvicorn app:app --host 127.0.0.1 --port 8001 --reload
uvicorn app:app --host 127.0.0.1 --port 8001 --reload
```

- **Website**: `http://127.0.0.1:8001/frontend/`
- **Admin Dashboard**: `http://127.0.0.1:8001/admin`
- **API Health**: `http://127.0.0.1:8001/api/health`

## Production Environment Variables (Render / `.env`)
- `DATABASE_URL` — Supabase PostgreSQL connection string (NEVER hardcode in code!)
- `ADMIN_PASSWORD` — Strong unique admin password
- `ADMIN_TOKEN_SECRET` — Random 64-char hex secret for signing Bearer sessions
- `ALLOWED_ORIGINS` — Comma-separated trusted frontend URLs (optional; defaults include Netlify & custom domain)
- `GEMINI_API_KEY` — Optional; enables LLM fallback in MT Assistant for rare edge-case queries
- `DEBUG` — Leave unset/`false` in production (hides `/api/docs`)
