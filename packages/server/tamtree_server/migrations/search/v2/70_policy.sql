-- Kind 'policy'. The body is the active version's text, as for personas.

CREATE FUNCTION search_upsert_policy(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT p.workspace_id, 'policy', p.id::text,
         p.name,
         'Policy · ' || p.enforcement::text,
         nullif(concat_ws(' ', 'policy', p.enforcement::text), ''),
         left(nullif(pv.content_md, ''), 2000),
         '/trust/policies/' || p.id,
         jsonb_strip_nulls(jsonb_build_object(
           'enforcement', p.enforcement::text,
           'enabled', p.enabled,
           'version', pv.version)),
         p.updated_at
    FROM policies p
    LEFT JOIN policy_versions pv ON pv.id = p.active_version_id
   WHERE p.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_policy_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'policy', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_policy(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_policy_ins_del AFTER INSERT OR DELETE ON policies
  FOR EACH ROW EXECUTE FUNCTION search_policy_trg();
CREATE TRIGGER search_policy_upd AFTER UPDATE OF name, enforcement, enabled, active_version_id ON policies
  FOR EACH ROW
  WHEN (OLD.name              IS DISTINCT FROM NEW.name
     OR OLD.enforcement       IS DISTINCT FROM NEW.enforcement
     OR OLD.enabled           IS DISTINCT FROM NEW.enabled
     OR OLD.active_version_id IS DISTINCT FROM NEW.active_version_id)
  EXECUTE FUNCTION search_policy_trg();
