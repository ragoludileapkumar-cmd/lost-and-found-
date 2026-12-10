# The Lost & Found Detective

An AI-powered, identity-verified Lost & Found platform for schools, colleges, universities, offices, and organisations — built on zero-budget free tiers and open-source tools.

## Architecture

```mermaid
flowchart LR
  User["React + Vite + Tailwind + i18next (/web)"] -->|Auth, Realtime, Storage| Supa["Supabase (Postgres + pgvector + RLS)"]
  User -->|REST + Bearer JWT| API["FastAPI Orchestrator (/agents)"]
  API -->|Service Role| Supa
  API --> Agents["11 Logical Agents"]
  Agents -->|GEMINI_API_KEY set| Gemini["Gemini 2.5 Flash + Embeddings"]
  Agents -->|GEMINI_API_KEY empty| Demo["Deterministic Demo Mode (is_demo=true)"]
```

See [docs/architecture.md](docs/architecture.md) for full details.

## Implemented vs Optional Features

**Implemented:**
- Multi-tenant database schema (`16` tables) with Postgres RLS, verified-user gating, and column-level revocation protecting `found_reports.private_identifying_details`.
- Private Supabase Storage buckets (`id-cards`, `item-photos`) with strict owner/institution policies.
- Python 3.11+ FastAPI service with `Orchestrator` and all `11` logical agents (`orchestrator`, `vision`, `description`, `location`, `matching`, `identity`, `verification`, `notification`, `institution`, `communication`, `recovery`).
- Hybrid matching with `pgvector` + configurable `institutions.matching_weights`, duplicate detection, and suspicious-claim flagging.
- Ownership verification with non-leaking questions and `lockout_max_attempts` enforcement.
- Valuable-item handover admin approval gate, HMAC-SHA256 signed QR receipts (`/receipts/:id` & `/verify-receipt/:token`), and immutable `audit_logs`.
- Full English (`en`) and Telugu (`te`) UI via `react-i18next`, interactive SVG Campus Zone Heatmap, and feature-detected Web Speech API voice input (`en-IN`, `te-IN`).

**Optional:**
- Live Gemini API (`GEMINI_API_KEY`): when empty, the system runs in deterministic Demo Mode (`is_demo = true` in DB + visible **Demo analysis** badge in UI).
- SMTP email delivery (`SMTP_HOST`, etc.): when unconfigured or in Demo Mode, emails are logged to `email_outbox` with `status = 'demo_queued'`.
- n8n daily unmatched digest (`/n8n/unmatched-digest-workflow.json`): core app works completely without n8n.

## Prerequisites
- Python 3.11+
- Node.js 18+ & npm
- Supabase CLI + Docker (for local Supabase) OR a free Supabase Cloud project

## Quick Start (Fresh Environment)

### 1. Start Supabase & Apply Migrations
```bash
supabase start
supabase db reset
```
*(Or link a cloud project with `supabase db push`.)*

### 2. Configure & Run `/agents`
```bash
cd agents
cp .env.example .env
# Fill SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY
# Leave GEMINI_API_KEY empty for Demo Mode, or set it for live Gemini AI
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### 3. Configure & Run `/web`
```bash
cd web
cp .env.example .env
# Fill VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_AGENT_API_URL=http://127.0.0.1:8000
npm install
npm run dev
```

## Environment Variables

| Service | Variable | Secret? | Description |
| :--- | :--- | :--- | :--- |
| `/web` | `VITE_SUPABASE_URL` | No | Supabase project URL |
| `/web` | `VITE_SUPABASE_ANON_KEY` | No | Supabase public anon key |
| `/web` | `VITE_AGENT_API_URL` | No | FastAPI backend URL |
| `/web` | `VITE_APP_MODE` | No | `demo` or `prod` |
| `/agents` | `SUPABASE_SERVICE_ROLE_KEY` | **Yes** | Supabase service role key (backend only) |
| `/agents` | `GEMINI_API_KEY` | **Yes** | Optional; empty enables Demo Mode |
| `/agents` | `GEMINI_MODEL` | No | Default `gemini-2.5-flash` |
| `/agents` | `QR_SIGNING_SECRET` | **Yes** | HMAC-SHA256 secret for QR receipts |
| `/agents` | `SMTP_*` | **Yes** | Optional SMTP credentials |

## Seeded Demo Accounts (`Password123!` for all)

| Role | Institution | Email | Verification |
| :--- | :--- | :--- | :--- |
| Member | `DIT-HYD` | `ananya.student@dit.edu.in` | `verified` |
| Member (Finder) | `DIT-HYD` | `ravi.finder@dit.edu.in` | `verified` |
| Member (Unverified) | `DIT-HYD` | `newuser.unverified@dit.edu.in` | `unverified` |
| Staff | `DIT-HYD` | `priya.staff@dit.edu.in` | `verified` |
| Security | `DIT-HYD` | `vikram.security@dit.edu.in` | `verified` |
| Admin | `DIT-HYD` | `meera.admin@dit.edu.in` | `verified` |
| Admin (Tenant 2) | `VCTP-BLR` | `arjun.vctp@vctp.co.in` | `verified` |

## Testing
```bash
cd agents
pytest -v
ruff check app tests
```

## Security Notes
- No secrets or service-role keys are ever placed in `/web`.
- `found_reports.private_identifying_details` has `SELECT` revoked from `anon` and `authenticated` in Postgres (`0003_rls_and_views.sql`) and is stripped from member-facing API responses.
- All state-changing operations enforce `institution_id` tenant isolation and `verification_status = 'verified'` in both RLS and FastAPI.
