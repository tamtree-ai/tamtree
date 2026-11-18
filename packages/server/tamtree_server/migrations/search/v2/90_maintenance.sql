-- search-box S4: reindex and reconcile over every kind in `search_sources()`.
-- Same contract as v1 (explicit workspace, SECURITY DEFINER, callers set
-- `app.workspace_id`); the kind list now lives in one place. The kind and
-- table names reach `format` only from `search_sources()`, never from a
-- caller: `p_kind` is matched against that list before anything runs.

CREATE OR REPLACE FUNCTION search_reindex(p_workspace uuid, p_kind text DEFAULT NULL) RETURNS integer
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  src record;
  written integer := 0;
  n integer;
BEGIN
  IF p_kind IS NOT NULL AND NOT EXISTS (SELECT 1 FROM search_sources() s WHERE s.kind = p_kind) THEN
    RAISE EXCEPTION 'search_reindex: unknown kind %', p_kind USING ERRCODE = '22023';
  END IF;
  DELETE FROM search_documents
   WHERE workspace_id = p_workspace AND (p_kind IS NULL OR kind = p_kind);
  FOR src IN SELECT * FROM search_sources() s WHERE p_kind IS NULL OR s.kind = p_kind LOOP
    EXECUTE format(
      'SELECT count(*) FROM (SELECT search_upsert_%s(x.id) FROM %I x'
      ' WHERE x.workspace_id = $1 AND (%s)) done', src.kind, src.tbl, src.live)
      INTO n USING p_workspace;
    written := written + n;
  END LOOP;
  RETURN written;
END $$;

CREATE OR REPLACE FUNCTION search_reconcile(p_workspace uuid)
  RETURNS TABLE (kind text, inserted integer, deleted integer)
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  src record;
BEGIN
  FOR src IN SELECT * FROM search_sources() LOOP
    EXECUTE format(
      'WITH gone AS (DELETE FROM search_documents d'
      '  WHERE d.workspace_id = $1 AND d.kind = %L'
      '    AND NOT EXISTS (SELECT 1 FROM %I x WHERE x.id::text = d.entity_id AND (%s))'
      '  RETURNING 1) SELECT count(*) FROM gone', src.kind, src.tbl, src.live)
      INTO deleted USING p_workspace;
    EXECUTE format(
      'SELECT count(*) FROM (SELECT search_upsert_%s(x.id) FROM %I x'
      ' WHERE x.workspace_id = $1 AND (%s)'
      '   AND NOT EXISTS (SELECT 1 FROM search_documents d'
      '                    WHERE d.workspace_id = $1 AND d.kind = %L'
      '                      AND d.entity_id = x.id::text)) done',
      src.kind, src.tbl, src.live, src.kind)
      INTO inserted USING p_workspace;
    kind := src.kind;
    RETURN NEXT;
  END LOOP;
END $$;

REVOKE EXECUTE ON FUNCTION search_upsert_knowledge(uuid), search_upsert_persona(uuid),
                           search_upsert_credential(uuid), search_upsert_model(uuid),
                           search_upsert_model_collection(uuid), search_upsert_asset(uuid),
                           search_upsert_eval(uuid), search_upsert_policy(uuid),
                           search_reindex(uuid, text), search_reconcile(uuid)
  FROM PUBLIC;
GRANT EXECUTE ON FUNCTION search_reconcile(uuid) TO tamtree_engine;

-- Backfill the new kinds in every existing workspace, once.
DO $$
DECLARE
  w uuid;
  k text;
BEGIN
  FOR w IN SELECT id FROM workspaces LOOP
    PERFORM set_config('app.workspace_id', w::text, true);
    FOREACH k IN ARRAY ARRAY['knowledge', 'persona', 'credential', 'model', 'model_collection',
                             'asset', 'eval', 'policy'] LOOP
      PERFORM search_reindex(w, k);
    END LOOP;
  END LOOP;
  PERFORM set_config('app.workspace_id', '', true);
END $$;
