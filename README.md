# DataStory

**Don't Just See Data. Understand Its Story.**

DataStory is an AI-powered web app that turns CSV and Excel files into data-quality checks, statistics, interactive charts, plain-language insights and PDF reports, without the user writing any code.

> Status: **Phase 2 — Dataset management** done (upload, private storage, preview, My Datasets). Next: Phase 3.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python, FastAPI |
| Data processing | pandas, NumPy, SciPy, openpyxl, xlrd |
| Auth, database, storage | Supabase (Auth, PostgreSQL with Row Level Security, private Storage) |
| Deployment (planned) | Vercel (frontend), Render (backend) |

## Project structure

```
datastory/
├── frontend/            Next.js app (landing, auth pages, dashboard)
├── backend/             FastAPI API + analysis services + pytest tests
│   ├── app/services/    profiling, cleaning, analytics, parsing, exporting
│   └── tests/
├── supabase/migrations/ Database schema and security policies
└── docs/                SRS v1.1 and Documentation Pack v1.1
```

## Run it locally

### 1. Supabase (one-time)
1. Create a free project at [supabase.com](https://supabase.com).
2. **SQL Editor → New query**, paste `supabase/migrations/0001_init.sql`, then **Run**.
3. **Authentication → URL Configuration**: set Site URL to `http://localhost:3000` and add `http://localhost:3000/auth/callback` to Redirect URLs.
4. **Project Settings → API Keys**: copy the Project URL and the publishable key.

### 2. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # then set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY
pytest -q                   # all tests should pass
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 3. Frontend (new terminal tab)
```bash
cd frontend
cp .env.example .env.local  # then add your Supabase URL and publishable key
npm install
npm run dev
```
Open http://localhost:3000

## Roadmap

- [x] Phase 1 — Foundation: auth, landing page, dashboard shell, schema, core services
- [x] Phase 2 — Dataset management: upload, parsing, preview, storage
- [ ] Phase 3 — Data intelligence: profiling and cleaning UI
- [ ] Phase 4 — Visual analytics: charts, KPI cards, filters, saved dashboards
- [ ] Phase 5 — AI insights and Ask Your Data
- [ ] Phase 6 — PDF and CSV reports, history
- [ ] Phase 7 — Testing and deployment

## Key rules

- Python does every calculation; the AI only explains verified numbers.
- The original upload is never modified; cleaning creates a new version.
- Every table is owner-only through Row Level Security.
