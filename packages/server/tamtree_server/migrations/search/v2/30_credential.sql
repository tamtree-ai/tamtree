-- Kind 'credential': the name and the provider type, nothing else.
--
-- NEVER read `data_enc` or `oauth_state` here. They hold the secret and the
-- OAuth state, and the index is readable by every member. The trigger watches
-- only `name` and `type`, so a token refresh does not even touch the row.
-- `test_search_index` asserts this file names neither column.

CREATE FUNCTION search_upsert_credential(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT c.workspace_id, 'credential', c.id::text,
         c.name,
         'Credential · ' || c.type,
         search_words(c.type),
         NULL,
         '/credentials/' || c.id || '/edit',
         jsonb_build_object('type', c.type),
         c.updated_at
    FROM credentials c
   WHERE c.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_credential_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'credential', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_credential(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_credential_ins_del AFTER INSERT OR DELETE ON credentials
  FOR EACH ROW EXECUTE FUNCTION search_credential_trg();
CREATE TRIGGER search_credential_upd AFTER UPDATE OF name, type ON credentials
  FOR EACH ROW
  WHEN (OLD.name IS DISTINCT FROM NEW.name OR OLD.type IS DISTINCT FROM NEW.type)
  EXECUTE FUNCTION search_credential_trg();
