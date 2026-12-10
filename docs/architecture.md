# Architecture Overview — The Lost & Found Detective

## System Architecture

```mermaid
flowchart LR
  User["Browser (React + Vite + Tailwind + i18next)"] -->|Auth, Realtime, Storage| Supa["Supabase (Auth, Postgres + pgvector, Storage, RLS)"]
  User -->|REST + Bearer JWT| API["FastAPI Agent Service (/agents)"]
  API -->|Service Role| Supa
  API --> Orch["Orchestrator (11 Logical Agents)"]
  Orch -->|When GEMINI_API_KEY set| Gemini["Google Gemini (gemini-2.5-flash + gemini-embedding-001)"]
  Orch -->|When GEMINI_API_KEY empty| Demo["Deterministic Demo Mode (is_demo = true)"]
  Orch -->|Optional SMTP or Demo Log| Outbox["notifications + email_outbox"]
  N8N["Optional n8n Workflow"] -.->|Daily Digest Trigger| API
```

## Multi-Agent Pipeline (11 Logical Agents)

1. **`orchestrator`**: Sequences workflows with retry + idempotency and logs every step to `agent_runs`.
2. **`vision`**: Extracts structured visual attributes (`color`, `material`, `brand_or_model`, `distinctive_marks`, `summary`) via Gemini multimodal or deterministic filename/hint Demo Mode.
3. **`description`**: Normalizes text descriptions, extracts keywords/identifiers, and computes 768-d embeddings (`gemini-embedding-001` or `demo-hash-768`).
4. **`location`**: Computes spatial proximity (`1.0` exact zone, `0.65` adjacent zone, `0.25` other) and exponential temporal decay (`exp(-|Δt_hours|/72)`).
5. **`matching`**: Pre-filters by `institution_id`, compatible category, `±30d` window, and `pgvector` top-k; computes weighted score from `institutions.matching_weights`, detects duplicates (`>= 0.80` within 48h), and computes suspicious-claim heuristics.
6. **`identity`**: Extracts institutional ID card fields via OCR and scores against `institution_memberships`.
7. **`verification`**: Generates non-leaking ownership questions from `private_identifying_details`, evaluates answers, and enforces `lockout_max_attempts`.
8. **`notification`**: Inserts Realtime `notifications` rows and writes `email_outbox` (`sent` via SMTP or `demo_queued`).
9. **`institution`**: Resolves institution routing, staff recipients, and valuable-item admin-approval requirements.
10. **`communication`**: Sanitizes and validates messages in claim/match threads.
11. **`recovery`**: Enforces mandatory admin approval for valuable items before handover, issues HMAC-SHA256 signed `qr_receipts`, and records immutable `audit_logs`.
