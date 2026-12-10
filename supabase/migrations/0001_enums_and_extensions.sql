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
