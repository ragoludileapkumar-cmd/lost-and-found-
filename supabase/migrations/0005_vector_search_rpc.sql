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
