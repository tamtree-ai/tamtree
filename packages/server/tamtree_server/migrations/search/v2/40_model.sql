-- Kinds 'model' (model profiles) and 'model_collection'. A profile's
-- `params` and `credential_id` are not read: params can carry headers.

CREATE FUNCTION search_upsert_model(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT m.workspace_id, 'model', m.id::text,
         m.name,
         concat_ws(' · ', m.provider, m.model),
         nullif(concat_ws(' ', search_words(m.provider), search_words(m.model), m.model,
                          search_words(m.modality)), ''),
         NULL,
         '/models/' || m.id,
         jsonb_strip_nulls(jsonb_build_object(
           'provider', m.provider,
           'model', m.model,
           'modality', m.modality,
           'default', m.is_default)),
         m.updated_at
    FROM model_profiles m
   WHERE m.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_model_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'model', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_model(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_model_ins_del AFTER INSERT OR DELETE ON model_profiles
  FOR EACH ROW EXECUTE FUNCTION search_model_trg();
CREATE TRIGGER search_model_upd AFTER UPDATE ON model_profiles
  FOR EACH ROW
  WHEN (OLD.name       IS DISTINCT FROM NEW.name
     OR OLD.provider   IS DISTINCT FROM NEW.provider
     OR OLD.model      IS DISTINCT FROM NEW.model
     OR OLD.modality   IS DISTINCT FROM NEW.modality
     OR OLD.is_default IS DISTINCT FROM NEW.is_default)
  EXECUTE FUNCTION search_model_trg();

CREATE FUNCTION search_upsert_model_collection(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT c.workspace_id, 'model_collection', c.id::text,
         c.name,
         'Model collection',
         nullif(concat_ws(' ', search_words(c.slug), search_words(c.modality)), ''),
         left(nullif(c.description, ''), 2000),
         '/model-collections/' || c.id,
         jsonb_strip_nulls(jsonb_build_object(
           'modality', c.modality,
           'builtin', c.builtin)),
         c.updated_at
    FROM model_collections c
   WHERE c.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_model_collection_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'model_collection', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_model_collection(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_model_collection_ins_del AFTER INSERT OR DELETE ON model_collections
  FOR EACH ROW EXECUTE FUNCTION search_model_collection_trg();
CREATE TRIGGER search_model_collection_upd AFTER UPDATE ON model_collections
  FOR EACH ROW
  WHEN (OLD.name        IS DISTINCT FROM NEW.name
     OR OLD.slug        IS DISTINCT FROM NEW.slug
     OR OLD.description IS DISTINCT FROM NEW.description
     OR OLD.modality    IS DISTINCT FROM NEW.modality
     OR OLD.builtin     IS DISTINCT FROM NEW.builtin)
  EXECUTE FUNCTION search_model_collection_trg();
