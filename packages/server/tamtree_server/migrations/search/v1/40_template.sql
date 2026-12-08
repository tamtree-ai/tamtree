-- Kind 'template': the workspace's own published templates (`templates`).
-- The built-in catalog ships as files, not rows, so it is not indexed here.

CREATE FUNCTION search_upsert_template(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT t.workspace_id, 'template', t.id::text,
         coalesce(nullif(t.catalog->>'title', ''), t.name),
         'Template · ' || coalesce(nullif(t.catalog->>'category', ''), 'uncategorised'),
         nullif(concat_ws(' ',
           search_words(t.slug),
           t.catalog->>'category',
           (SELECT string_agg(search_words(i), ' ')
              FROM jsonb_array_elements_text(
                     CASE WHEN jsonb_typeof(t.catalog->'integrations') = 'array'
                          THEN t.catalog->'integrations' ELSE '[]'::jsonb END) i)), ''),
         left(nullif(t.catalog->>'summary', ''), 2000),
         '/templates/' || t.source::text || '/' || t.slug,
         jsonb_strip_nulls(jsonb_build_object(
           'category', t.catalog->>'category',
           'source', t.source,
           'version', t.version)),
         t.updated_at
    FROM templates t
   WHERE t.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_template_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'template', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_template(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_template_ins_del AFTER INSERT OR DELETE ON templates
  FOR EACH ROW EXECUTE FUNCTION search_template_trg();
CREATE TRIGGER search_template_upd AFTER UPDATE OF name, slug, catalog, version, source ON templates
  FOR EACH ROW
  WHEN (OLD.name    IS DISTINCT FROM NEW.name
     OR OLD.slug    IS DISTINCT FROM NEW.slug
     OR OLD.catalog IS DISTINCT FROM NEW.catalog
     OR OLD.version IS DISTINCT FROM NEW.version
     OR OLD.source  IS DISTINCT FROM NEW.source)
  EXECUTE FUNCTION search_template_trg();
