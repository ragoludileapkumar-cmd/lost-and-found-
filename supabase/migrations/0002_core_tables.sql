-- 0002_core_tables.sql
-- Core tables, indexes, and updated_at triggers

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

CREATE TABLE IF NOT EXISTS public.institutions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  code TEXT NOT NULL UNIQUE,
  matching_weights JSONB NOT NULL DEFAULT '{"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10}'::jsonb,
  valuable_threshold_inr NUMERIC NOT NULL DEFAULT 5000,
  lockout_max_attempts INT NOT NULL DEFAULT 3,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL,
  institution_id UUID REFERENCES public.institutions(id) ON DELETE RESTRICT,
  institutional_id_number TEXT,
  member_type TEXT NOT NULL DEFAULT 'student',
  role public.member_role NOT NULL DEFAULT 'member',
  is_super_admin BOOLEAN NOT NULL DEFAULT FALSE,
  verification_status public.verification_status NOT NULL DEFAULT 'unverified',
  preferred_lang TEXT NOT NULL DEFAULT 'en',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.institution_memberships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  institutional_id_number TEXT NOT NULL,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL,
  member_type TEXT NOT NULL DEFAULT 'student',
  UNIQUE (institution_id, institutional_id_number)
);

CREATE TABLE IF NOT EXISTS public.id_verifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL,
  ocr_extracted JSONB NOT NULL DEFAULT '{}'::jsonb,
  match_score NUMERIC NOT NULL DEFAULT 0,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  status public.verification_status NOT NULL DEFAULT 'pending_admin',
  reviewer_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  review_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_id_verifications_updated_at ON public.id_verifications;
CREATE TRIGGER trg_id_verifications_updated_at
  BEFORE UPDATE ON public.id_verifications
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.campus_zones (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  code TEXT NOT NULL,
  x_norm REAL NOT NULL CHECK (x_norm >= 0 AND x_norm <= 1),
  y_norm REAL NOT NULL CHECK (y_norm >= 0 AND y_norm <= 1),
  adjacent_zone_ids UUID[] NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (institution_id, code)
);

CREATE TABLE IF NOT EXISTS public.lost_claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  claimant_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  category TEXT NOT NULL,
  attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
  photo_paths TEXT[] NOT NULL DEFAULT '{}',
  zone_id UUID REFERENCES public.campus_zones(id) ON DELETE SET NULL,
  location_detail TEXT,
  lost_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  is_valuable BOOLEAN NOT NULL DEFAULT FALSE,
  estimated_value_inr NUMERIC,
  suspicious_score REAL NOT NULL DEFAULT 0,
  suspicious_reasons TEXT[] NOT NULL DEFAULT '{}',
  duplicate_of_id UUID REFERENCES public.lost_claims(id) ON DELETE SET NULL,
  status public.claim_status NOT NULL DEFAULT 'open',
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  embedding vector(768),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_lost_claims_updated_at ON public.lost_claims;
CREATE TRIGGER trg_lost_claims_updated_at
  BEFORE UPDATE ON public.lost_claims
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.found_reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  finder_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  public_description TEXT NOT NULL,
  private_identifying_details TEXT NOT NULL,
  category TEXT NOT NULL,
  attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
  photo_paths TEXT[] NOT NULL DEFAULT '{}',
  zone_id UUID REFERENCES public.campus_zones(id) ON DELETE SET NULL,
  location_detail TEXT,
  found_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  is_valuable BOOLEAN NOT NULL DEFAULT FALSE,
  estimated_value_inr NUMERIC,
  inventory_code TEXT UNIQUE,
  status public.found_status NOT NULL DEFAULT 'available',
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  embedding vector(768),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_found_reports_updated_at ON public.found_reports;
CREATE TRIGGER trg_found_reports_updated_at
  BEFORE UPDATE ON public.found_reports
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  lost_claim_id UUID NOT NULL REFERENCES public.lost_claims(id) ON DELETE CASCADE,
  found_report_id UUID NOT NULL REFERENCES public.found_reports(id) ON DELETE CASCADE,
  total_score REAL NOT NULL,
  score_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
  explanation TEXT NOT NULL,
  status public.match_status NOT NULL DEFAULT 'proposed',
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (lost_claim_id, found_report_id)
);

CREATE TABLE IF NOT EXISTS public.ownership_claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  match_id UUID NOT NULL REFERENCES public.matches(id) ON DELETE CASCADE,
  lost_claim_id UUID NOT NULL REFERENCES public.lost_claims(id) ON DELETE CASCADE,
  found_report_id UUID NOT NULL REFERENCES public.found_reports(id) ON DELETE CASCADE,
  claimant_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  questions JSONB NOT NULL DEFAULT '[]'::jsonb,
  answers JSONB NOT NULL DEFAULT '[]'::jsonb,
  similarity_score REAL NOT NULL DEFAULT 0,
  attempt_count INT NOT NULL DEFAULT 0,
  status public.ownership_claim_status NOT NULL DEFAULT 'submitted',
  admin_approved_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  admin_approved_at TIMESTAMPTZ,
  reviewer_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_ownership_claims_updated_at ON public.ownership_claims;
CREATE TRIGGER trg_ownership_claims_updated_at
  BEFORE UPDATE ON public.ownership_claims
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.handovers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  ownership_claim_id UUID NOT NULL REFERENCES public.ownership_claims(id) ON DELETE CASCADE,
  lost_claim_id UUID NOT NULL REFERENCES public.lost_claims(id) ON DELETE CASCADE,
  found_report_id UUID NOT NULL REFERENCES public.found_reports(id) ON DELETE CASCADE,
  recipient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  handed_over_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  admin_approved_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  requires_admin_approval BOOLEAN NOT NULL DEFAULT FALSE,
  status public.handover_status NOT NULL DEFAULT 'ready_for_handover',
  handed_over_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.qr_receipts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  handover_id UUID NOT NULL UNIQUE REFERENCES public.handovers(id) ON DELETE CASCADE,
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  receipt_code TEXT NOT NULL UNIQUE,
  token_signature TEXT NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  verified_count INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS public.messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  match_id UUID REFERENCES public.matches(id) ON DELETE CASCADE,
  lost_claim_id UUID REFERENCES public.lost_claims(id) ON DELETE CASCADE,
  sender_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  recipient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  link_path TEXT NOT NULL DEFAULT '/dashboard',
  read BOOLEAN NOT NULL DEFAULT FALSE,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.email_outbox (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  recipient_email TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  delivery_mode TEXT NOT NULL DEFAULT 'demo',
  status TEXT NOT NULL DEFAULT 'demo_queued',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.agent_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  workflow_id UUID NOT NULL,
  agent_name TEXT NOT NULL,
  input_refs JSONB NOT NULL DEFAULT '{}'::jsonb,
  output_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
  model_or_mode TEXT NOT NULL,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  duration_ms INT NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'completed',
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id UUID NOT NULL REFERENCES public.institutions(id) ON DELETE CASCADE,
  actor_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id UUID,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for performance and vector search
CREATE INDEX IF NOT EXISTS idx_profiles_institution ON public.profiles(institution_id);
CREATE INDEX IF NOT EXISTS idx_lost_claims_inst_status ON public.lost_claims(institution_id, status);
CREATE INDEX IF NOT EXISTS idx_lost_claims_claimant ON public.lost_claims(claimant_id);
CREATE INDEX IF NOT EXISTS idx_found_reports_inst_status ON public.found_reports(institution_id, status);
CREATE INDEX IF NOT EXISTS idx_matches_lost_claim ON public.matches(lost_claim_id);
CREATE INDEX IF NOT EXISTS idx_matches_found_report ON public.matches(found_report_id);
CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON public.notifications(recipient_id, read);
CREATE INDEX IF NOT EXISTS idx_agent_runs_workflow ON public.agent_runs(workflow_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_inst ON public.audit_logs(institution_id, created_at DESC);

-- IVFFlat / HNSW vector index for pgvector cosine similarity
CREATE INDEX IF NOT EXISTS idx_lost_claims_embedding ON public.lost_claims USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_found_reports_embedding ON public.found_reports USING hnsw (embedding vector_cosine_ops);
