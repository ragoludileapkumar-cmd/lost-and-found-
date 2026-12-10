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
