# Free-Tier Deployment Guide

## 1. Supabase (Free Tier)
1. Create a free project at https://supabase.com or run locally with `supabase start`.
2. Push migrations in `/supabase/migrations/` (`0001` through `0005`):
   ```bash
   supabase link --project-ref <your-project-ref>
   supabase db push
   ```
3. Copy your project URL, `anon` key, and `service_role` key.

## 2. FastAPI Agent Service (`/agents`)
Deploy on Render, Railway, or Fly.io free tier:
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment variables: see `agents/.env.example` (`GEMINI_API_KEY` optional; leave empty for Demo Mode).

## 3. React Frontend (`/web`)
Deploy on Vercel, Netlify, or Cloudflare Pages free tier:
- Root directory: `web`
- Build command: `npm run build`
- Output directory: `dist`
- Environment variables: `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_AGENT_API_URL`, `VITE_APP_MODE` (no secrets).

## 4. Seed Demo Data
From `/agents`:
```bash
python -m app.seed
```
