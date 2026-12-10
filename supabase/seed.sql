-- supabase/seed.sql
-- Baseline institutions & campus zones (idempotent).
-- Full multi-role user, claims, found reports, matches, and notifications seed is run via `python -m app.seed` in /agents.

INSERT INTO public.institutions (id, name, code, matching_weights, valuable_threshold_inr, lockout_max_attempts)
VALUES
  (
    '11111111-1111-1111-1111-111111111111',
    'Deccan Institute of Technology',
    'DIT-HYD',
    '{"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10}'::jsonb,
    5000,
    3
  ),
  (
    '22222222-2222-2222-2222-222222222222',
    'Vindhya Corporate Tech Park',
    'VCTP-BLR',
    '{"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10}'::jsonb,
    8000,
    3
  )
ON CONFLICT (code) DO NOTHING;
