-- Kind 'persona'. The body is the active version's text: a new version is a
-- new row plus an `active_version_id` update, so watching the persona row is
-- enough.

CREATE FUNCTION search_upsert_persona(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT p.workspace_id, 'persona', p.id::text,
         p.name,
         'Persona',
         search_words(p.name),
         left(nullif(pv.content_md, ''), 2000),
         '/personas/' || p.id,
         jsonb_strip_nulls(jsonb_build_object('version', pv.version)),
         p.updated_at
    FROM personas p
    LEFT JOIN persona_versions pv ON pv.id = p.active_version_id
   WHERE p.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_persona_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'persona', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_persona(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_persona_ins_del AFTER INSERT OR DELETE ON personas
  FOR EACH ROW EXECUTE FUNCTION search_persona_trg();
CREATE TRIGGER search_persona_upd AFTER UPDATE OF name, active_version_id ON personas
  FOR EACH ROW
  WHEN (OLD.name              IS DISTINCT FROM NEW.name
     OR OLD.active_version_id IS DISTINCT FROM NEW.active_version_id)
  EXECUTE FUNCTION search_persona_trg();
