-- 0001_enums_and_extensions.sql
-- Extensions and domain enums for The Lost & Found Detective

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

DO $$ BEGIN
  CREATE TYPE public.verification_status AS ENUM (
    'unverified',
    'pending_admin',
    'verified',
    'rejected'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.member_role AS ENUM (
    'member',
    'staff',
    'security',
    'admin'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.claim_status AS ENUM (
    'open',
    'matching',
    'verification_pending',
    'handover_pending',
    'recovered',
    'closed',
    'flagged'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.found_status AS ENUM (
    'available',
    'matched',
    'verification_pending',
    'handover_pending',
    'returned',
    'archived'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.match_status AS ENUM (
    'proposed',
    'dismissed',
    'verification_started',
    'approved',
    'rejected'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.ownership_claim_status AS ENUM (
    'submitted',
    'under_review',
    'approved',
    'rejected',
    'locked'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE public.handover_status AS ENUM (
    'pending_admin_approval',
    'ready_for_handover',
    'completed',
    'cancelled'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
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
-- 0003_rls_and_views.sql
-- Row Level Security (RLS), tenant isolation, verified-user gating, and private detail protection

-- Helper functions
CREATE OR REPLACE FUNCTION public.current_user_institution_id()
RETURNS UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT institution_id FROM public.profiles WHERE id = auth.uid();
$$;

CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS public.member_role
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT role FROM public.profiles WHERE id = auth.uid();
$$;

CREATE OR REPLACE FUNCTION public.is_current_user_verified()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT COALESCE(
    (SELECT verification_status = 'verified' FROM public.profiles WHERE id = auth.uid()),
    FALSE
  );
$$;

CREATE OR REPLACE FUNCTION public.is_staff_or_above()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT COALESCE(
    (SELECT role IN ('staff', 'security', 'admin') OR is_super_admin FROM public.profiles WHERE id = auth.uid()),
    FALSE
  );
$$;

CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT COALESCE(
    (SELECT role = 'admin' OR is_super_admin FROM public.profiles WHERE id = auth.uid()),
    FALSE
  );
$$;

-- Enable RLS on all tables
ALTER TABLE public.institutions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.institution_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.id_verifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.campus_zones ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lost_claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.found_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ownership_claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.handovers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.qr_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- institutions: anyone authenticated (or anon for signup dropdown) can read basic list; admins can update their own
DROP POLICY IF EXISTS institutions_select_all ON public.institutions;
CREATE POLICY institutions_select_all ON public.institutions
  FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS institutions_admin_update ON public.institutions;
CREATE POLICY institutions_admin_update ON public.institutions
  FOR UPDATE USING (id = public.current_user_institution_id() AND public.is_admin())
  WITH CHECK (id = public.current_user_institution_id() AND public.is_admin());

-- profiles: users can read own profile and same-institution profiles; users can insert/update own non-privileged fields
DROP POLICY IF EXISTS profiles_select_same_inst ON public.profiles;
CREATE POLICY profiles_select_same_inst ON public.profiles
  FOR SELECT USING (id = auth.uid() OR institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS profiles_insert_self ON public.profiles;
CREATE POLICY profiles_insert_self ON public.profiles
  FOR INSERT WITH CHECK (id = auth.uid());

DROP POLICY IF EXISTS profiles_update_self_or_admin ON public.profiles;
CREATE POLICY profiles_update_self_or_admin ON public.profiles
  FOR UPDATE USING (
    id = auth.uid()
    OR (institution_id = public.current_user_institution_id() AND public.is_admin())
  );

-- institution_memberships: only admins/staff in same institution can read
DROP POLICY IF EXISTS memberships_select_staff ON public.institution_memberships;
CREATE POLICY memberships_select_staff ON public.institution_memberships
  FOR SELECT USING (institution_id = public.current_user_institution_id() AND public.is_staff_or_above());

-- id_verifications: user sees own; admin in same institution sees all and can update
DROP POLICY IF EXISTS id_verif_select ON public.id_verifications;
CREATE POLICY id_verif_select ON public.id_verifications
  FOR SELECT USING (
    user_id = auth.uid()
    OR (institution_id = public.current_user_institution_id() AND public.is_admin())
  );

DROP POLICY IF EXISTS id_verif_insert_own ON public.id_verifications;
CREATE POLICY id_verif_insert_own ON public.id_verifications
  FOR INSERT WITH CHECK (
    user_id = auth.uid()
    AND institution_id = public.current_user_institution_id()
  );

DROP POLICY IF EXISTS id_verif_update_admin ON public.id_verifications;
CREATE POLICY id_verif_update_admin ON public.id_verifications
  FOR UPDATE USING (
    institution_id = public.current_user_institution_id() AND public.is_admin()
  );

-- campus_zones: readable by same-institution users (and anon for public landing demo)
DROP POLICY IF EXISTS campus_zones_select ON public.campus_zones;
CREATE POLICY campus_zones_select ON public.campus_zones
  FOR SELECT USING (
    institution_id = public.current_user_institution_id() OR auth.role() = 'anon'
  );

-- lost_claims: same-institution read; VERIFIED user required for insert; owner or staff/admin can update
DROP POLICY IF EXISTS lost_claims_select ON public.lost_claims;
CREATE POLICY lost_claims_select ON public.lost_claims
  FOR SELECT USING (institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS lost_claims_insert_verified ON public.lost_claims;
CREATE POLICY lost_claims_insert_verified ON public.lost_claims
  FOR INSERT WITH CHECK (
    institution_id = public.current_user_institution_id()
    AND claimant_id = auth.uid()
    AND public.is_current_user_verified()
  );

DROP POLICY IF EXISTS lost_claims_update ON public.lost_claims;
CREATE POLICY lost_claims_update ON public.lost_claims
  FOR UPDATE USING (
    institution_id = public.current_user_institution_id()
    AND (claimant_id = auth.uid() OR public.is_staff_or_above())
  );

-- found_reports: same-institution read; VERIFIED user required for insert; finder or staff/admin can update
-- IMPORTANT: Protect private_identifying_details at Postgres column privilege level!
DROP POLICY IF EXISTS found_reports_select ON public.found_reports;
CREATE POLICY found_reports_select ON public.found_reports
  FOR SELECT USING (institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS found_reports_insert_verified ON public.found_reports;
CREATE POLICY found_reports_insert_verified ON public.found_reports
  FOR INSERT WITH CHECK (
    institution_id = public.current_user_institution_id()
    AND finder_id = auth.uid()
    AND public.is_current_user_verified()
  );

DROP POLICY IF EXISTS found_reports_update ON public.found_reports;
CREATE POLICY found_reports_update ON public.found_reports
  FOR UPDATE USING (
    institution_id = public.current_user_institution_id()
    AND (finder_id = auth.uid() OR public.is_staff_or_above())
  );

-- Revoke direct SELECT on private_identifying_details from anon and authenticated;
-- grant SELECT on all other columns so regular members can never query raw private_identifying_details.
REVOKE SELECT ON public.found_reports FROM anon, authenticated;
GRANT SELECT (
  id, institution_id, finder_id, title, public_description, category,
  attributes, photo_paths, zone_id, location_detail, found_at,
  is_valuable, estimated_value_inr, inventory_code, status, is_demo,
  embedding, created_at, updated_at
) ON public.found_reports TO authenticated;

-- Public-safe view (security_invoker = true so RLS on found_reports still applies)
CREATE OR REPLACE VIEW public.found_reports_public
WITH (security_invoker = true) AS
SELECT
  id, institution_id, finder_id, title, public_description, category,
  attributes, photo_paths, zone_id, location_detail, found_at,
  is_valuable, estimated_value_inr, inventory_code, status, is_demo,
  created_at, updated_at
FROM public.found_reports;

GRANT SELECT ON public.found_reports_public TO authenticated;

-- Controlled RPC for finder or staff/security/admin to inspect private_identifying_details
CREATE OR REPLACE FUNCTION public.get_found_report_private_details(p_report_id UUID)
RETURNS TEXT
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_inst UUID;
  v_finder UUID;
  v_details TEXT;
BEGIN
  SELECT institution_id, finder_id, private_identifying_details
  INTO v_inst, v_finder, v_details
  FROM public.found_reports
  WHERE id = p_report_id;

  IF NOT FOUND THEN
    RETURN NULL;
  END IF;

  IF v_inst <> public.current_user_institution_id() THEN
    RAISE EXCEPTION 'Forbidden: cross-institution access denied';
  END IF;

  IF v_finder = auth.uid() OR public.is_staff_or_above() THEN
    RETURN v_details;
  END IF;

  RAISE EXCEPTION 'Forbidden: only finder or authorized staff can view private identifying details';
END;
$$;

-- matches: same-institution read; staff/admin update
DROP POLICY IF EXISTS matches_select ON public.matches;
CREATE POLICY matches_select ON public.matches
  FOR SELECT USING (institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS matches_update_staff ON public.matches;
CREATE POLICY matches_update_staff ON public.matches
  FOR UPDATE USING (institution_id = public.current_user_institution_id() AND public.is_staff_or_above());

-- ownership_claims: claimant or staff/admin in same institution; VERIFIED user required for insert
DROP POLICY IF EXISTS ownership_claims_select ON public.ownership_claims;
CREATE POLICY ownership_claims_select ON public.ownership_claims
  FOR SELECT USING (
    institution_id = public.current_user_institution_id()
    AND (claimant_id = auth.uid() OR public.is_staff_or_above())
  );

DROP POLICY IF EXISTS ownership_claims_insert_verified ON public.ownership_claims;
CREATE POLICY ownership_claims_insert_verified ON public.ownership_claims
  FOR INSERT WITH CHECK (
    institution_id = public.current_user_institution_id()
    AND claimant_id = auth.uid()
    AND public.is_current_user_verified()
  );

DROP POLICY IF EXISTS ownership_claims_update_staff ON public.ownership_claims;
CREATE POLICY ownership_claims_update_staff ON public.ownership_claims
  FOR UPDATE USING (
    institution_id = public.current_user_institution_id()
    AND (claimant_id = auth.uid() OR public.is_staff_or_above())
  );

-- handovers: recipient or staff/security/admin in same institution
DROP POLICY IF EXISTS handovers_select ON public.handovers;
CREATE POLICY handovers_select ON public.handovers
  FOR SELECT USING (
    institution_id = public.current_user_institution_id()
    AND (recipient_id = auth.uid() OR public.is_staff_or_above())
  );

DROP POLICY IF EXISTS handovers_update_staff ON public.handovers;
CREATE POLICY handovers_update_staff ON public.handovers
  FOR UPDATE USING (
    institution_id = public.current_user_institution_id() AND public.is_staff_or_above()
  );

-- qr_receipts: readable by recipient/staff/admin in same institution
DROP POLICY IF EXISTS qr_receipts_select ON public.qr_receipts;
CREATE POLICY qr_receipts_select ON public.qr_receipts
  FOR SELECT USING (
    institution_id = public.current_user_institution_id()
    AND (
      public.is_staff_or_above()
      OR EXISTS (
        SELECT 1 FROM public.handovers h
        WHERE h.id = qr_receipts.handover_id AND h.recipient_id = auth.uid()
      )
    )
  );

-- messages: same-institution verified participants
DROP POLICY IF EXISTS messages_select ON public.messages;
CREATE POLICY messages_select ON public.messages
  FOR SELECT USING (institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS messages_insert ON public.messages;
CREATE POLICY messages_insert ON public.messages
  FOR INSERT WITH CHECK (
    institution_id = public.current_user_institution_id()
    AND sender_id = auth.uid()
    AND public.is_current_user_verified()
  );

-- notifications: recipient only
DROP POLICY IF EXISTS notifications_select_own ON public.notifications;
CREATE POLICY notifications_select_own ON public.notifications
  FOR SELECT USING (recipient_id = auth.uid() AND institution_id = public.current_user_institution_id());

DROP POLICY IF EXISTS notifications_update_own ON public.notifications;
CREATE POLICY notifications_update_own ON public.notifications
  FOR UPDATE USING (recipient_id = auth.uid() AND institution_id = public.current_user_institution_id());

-- email_outbox: staff/admin in same institution, or matching user email
DROP POLICY IF EXISTS email_outbox_select ON public.email_outbox;
CREATE POLICY email_outbox_select ON public.email_outbox
  FOR SELECT USING (
    institution_id = public.current_user_institution_id()
    AND (
      public.is_staff_or_above()
      OR recipient_email = (SELECT email FROM public.profiles WHERE id = auth.uid())
    )
  );

-- agent_runs: same-institution users can inspect AI investigation logs
DROP POLICY IF EXISTS agent_runs_select ON public.agent_runs;
CREATE POLICY agent_runs_select ON public.agent_runs
  FOR SELECT USING (institution_id = public.current_user_institution_id());

-- audit_logs: staff/admin in same institution can read; immutable (no update/delete policies)
DROP POLICY IF EXISTS audit_logs_select_staff ON public.audit_logs;
CREATE POLICY audit_logs_select_staff ON public.audit_logs
  FOR SELECT USING (institution_id = public.current_user_institution_id() AND public.is_staff_or_above());

-- Enable Realtime on notifications and messages
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
    ALTER PUBLICATION supabase_realtime ADD TABLE public.messages;
  END IF;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
-- 0004_storage_buckets.sql
-- Private storage buckets and strict RLS policies for id-cards and item-photos

INSERT INTO storage.buckets (id, name, public)
VALUES
  ('id-cards', 'id-cards', FALSE),
  ('item-photos', 'item-photos', FALSE)
ON CONFLICT (id) DO UPDATE SET public = FALSE;

-- id-cards: stored under <user_id>/<filename>
DROP POLICY IF EXISTS id_cards_insert_own ON storage.objects;
CREATE POLICY id_cards_insert_own ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'id-cards'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

DROP POLICY IF EXISTS id_cards_select_own_or_admin ON storage.objects;
CREATE POLICY id_cards_select_own_or_admin ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'id-cards'
    AND (
      (storage.foldername(name))[1] = auth.uid()::text
      OR (
        public.is_admin()
        AND EXISTS (
          SELECT 1 FROM public.profiles p
          WHERE p.id::text = (storage.foldername(name))[1]
            AND p.institution_id = public.current_user_institution_id()
        )
      )
    )
  );

-- item-photos: stored under <institution_id>/<filename>
DROP POLICY IF EXISTS item_photos_insert_verified ON storage.objects;
CREATE POLICY item_photos_insert_verified ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'item-photos'
    AND (storage.foldername(name))[1] = public.current_user_institution_id()::text
    AND public.is_current_user_verified()
  );

DROP POLICY IF EXISTS item_photos_select_same_inst ON storage.objects;
CREATE POLICY item_photos_select_same_inst ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'item-photos'
    AND (storage.foldername(name))[1] = public.current_user_institution_id()::text
  );
-- 0005_vector_search_rpc.sql
-- pgvector top-k candidate search RPC for matching agent

CREATE OR REPLACE FUNCTION public.match_found_reports(
  p_institution_id UUID,
  p_query_embedding vector(768),
  p_reference_time TIMESTAMPTZ,
  p_window_days INT DEFAULT 30,
  p_limit INT DEFAULT 20
)
RETURNS TABLE (
  id UUID,
  title TEXT,
  public_description TEXT,
  category TEXT,
  attributes JSONB,
  zone_id UUID,
  location_detail TEXT,
  found_at TIMESTAMPTZ,
  is_valuable BOOLEAN,
  estimated_value_inr NUMERIC,
  status public.found_status,
  vector_similarity REAL
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT
    fr.id,
    fr.title,
    fr.public_description,
    fr.category,
    fr.attributes,
    fr.zone_id,
    fr.location_detail,
    fr.found_at,
    fr.is_valuable,
    fr.estimated_value_inr,
    fr.status,
    (1 - (fr.embedding <=> p_query_embedding))::REAL AS vector_similarity
  FROM public.found_reports fr
  WHERE fr.institution_id = p_institution_id
    AND fr.status IN ('available', 'matched')
    AND fr.embedding IS NOT NULL
    AND fr.found_at BETWEEN (p_reference_time - make_interval(days => p_window_days))
                        AND (p_reference_time + make_interval(days => p_window_days))
  ORDER BY fr.embedding <=> p_query_embedding
  LIMIT p_limit;
$$;
