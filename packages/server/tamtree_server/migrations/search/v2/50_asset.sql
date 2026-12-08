-- Kind 'asset'. Soft-deleted assets (in the trash) are not searchable; a
-- restore brings the row back. `last_used_at` is bumped on every use and is
-- not watched. Access is `read:assets`, applied by the query side.

CREATE FUNCTION search_upsert_asset(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT a.workspace_id, 'asset', a.id::text,
         a.name,
         concat_ws(' · ', initcap(a.kind), nullif(a.folder, '')),
         nullif(concat_ws(' ', a.kind, search_words(a.mime_type), search_words(a.folder),
           (SELECT string_agg(t, ' ')
              FROM jsonb_array_elements_text(
                     CASE WHEN jsonb_typeof(a.metadata->'tags') = 'array'
                          THEN a.metadata->'tags' ELSE '[]'::jsonb END) t)), ''),
         NULL,
         '/assets/' || a.id,
         jsonb_strip_nulls(jsonb_build_object(
           'asset_kind', a.kind,
           'mime_type', a.mime_type,
           'size_bytes', a.size_bytes,
           'folder', nullif(a.folder, ''))),
         a.updated_at
    FROM assets a
   WHERE a.id = p_id AND a.deleted_at IS NULL
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_asset_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND NEW.deleted_at IS NOT NULL) THEN
    PERFORM search_delete(OLD.workspace_id, 'asset', OLD.id::text);
    RETURN NULL;
  END IF;
  PERFORM search_upsert_asset(NEW.id);
  RETURN NULL;
END $$;

CREATE TRIGGER search_asset_ins_del AFTER INSERT OR DELETE ON assets
  FOR EACH ROW EXECUTE FUNCTION search_asset_trg();
CREATE TRIGGER search_asset_upd AFTER UPDATE ON assets
  FOR EACH ROW
  WHEN (OLD.name       IS DISTINCT FROM NEW.name
     OR OLD.kind       IS DISTINCT FROM NEW.kind
     OR OLD.mime_type  IS DISTINCT FROM NEW.mime_type
     OR OLD.size_bytes IS DISTINCT FROM NEW.size_bytes
     OR OLD.folder     IS DISTINCT FROM NEW.folder
     OR OLD.metadata   IS DISTINCT FROM NEW.metadata
     OR OLD.deleted_at IS DISTINCT FROM NEW.deleted_at)
  EXECUTE FUNCTION search_asset_trg();
