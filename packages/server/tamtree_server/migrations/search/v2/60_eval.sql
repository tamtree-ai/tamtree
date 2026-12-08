-- Kind 'eval' (eval suites). The last score is a live detail (query time).

CREATE FUNCTION search_upsert_eval(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT s.workspace_id, 'eval', s.id::text,
         s.name,
         'Eval suite',
         nullif(concat_ws(' ', 'eval', search_words(s.kind)), ''),
         left(nullif(s.description, ''), 2000),
         '/evals/' || s.id,
         jsonb_strip_nulls(jsonb_build_object(
           'suite_kind', s.kind,
           'flow_id', s.flow_id)),
         s.updated_at
    FROM eval_suites s
   WHERE s.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_eval_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'eval', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_eval(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_eval_ins_del AFTER INSERT OR DELETE ON eval_suites
  FOR EACH ROW EXECUTE FUNCTION search_eval_trg();
CREATE TRIGGER search_eval_upd AFTER UPDATE OF name, description, kind, flow_id ON eval_suites
  FOR EACH ROW
  WHEN (OLD.name        IS DISTINCT FROM NEW.name
     OR OLD.description IS DISTINCT FROM NEW.description
     OR OLD.kind        IS DISTINCT FROM NEW.kind
     OR OLD.flow_id     IS DISTINCT FROM NEW.flow_id)
  EXECUTE FUNCTION search_eval_trg();
