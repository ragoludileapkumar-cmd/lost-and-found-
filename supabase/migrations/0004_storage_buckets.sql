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
