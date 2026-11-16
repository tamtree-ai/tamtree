-- The safety net: `tamtree search reindex` and the nightly reconcile.
--
-- Both take the workspace explicitly and filter on it, rather than trusting
-- RLS alone: they are SECURITY DEFINER, and a definer that bypasses RLS (a
-- superuser owner, as in dev) would otherwise see every tenant. Callers also
-- set `app.workspace_id`, so an owner that does not bypass RLS sees the rows.

-- Rebuild one workspace's rows from scratch, for one kind or all of them.
-- Returns the number of rows written.
CREATE FUNCTION search_reindex(p_workspace uuid, p_kind text DEFAULT NULL) RETURNS integer
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  written integer := 0;
  n integer;
BEGIN
  IF p_kind IS NOT NULL AND p_kind NOT IN ('flow', 'agent', 'skill', 'template') THEN
    RAISE EXCEPTION 'search_reindex: unknown kind %', p_kind USING ERRCODE = '22023';
  END IF;
  DELETE FROM search_documents
   WHERE workspace_id = p_workspace AND (p_kind IS NULL OR kind = p_kind);
  IF p_kind IS NULL OR p_kind = 'flow' THEN
    PERFORM search_upsert_flow(id) FROM flows WHERE workspace_id = p_workspace;
    GET DIAGNOSTICS n = ROW_COUNT; written := written + n;
  END IF;
  IF p_kind IS NULL OR p_kind = 'agent' THEN
    PERFORM search_upsert_agent(id) FROM agents WHERE workspace_id = p_workspace;
    GET DIAGNOSTICS n = ROW_COUNT; written := written + n;
  END IF;
  IF p_kind IS NULL OR p_kind = 'skill' THEN
    PERFORM search_upsert_skill(id) FROM skills WHERE workspace_id = p_workspace;
    GET DIAGNOSTICS n = ROW_COUNT; written := written + n;
  END IF;
  IF p_kind IS NULL OR p_kind = 'template' THEN
    PERFORM search_upsert_template(id) FROM templates WHERE workspace_id = p_workspace;
    GET DIAGNOSTICS n = ROW_COUNT; written := written + n;
  END IF;
  RETURN written;
END $$;

-- Insert rows that are missing and delete rows whose entity is gone. A
-- non-zero count means a trigger missed a write path; the caller logs it.
CREATE FUNCTION search_reconcile(p_workspace uuid)
  RETURNS TABLE (kind text, inserted integer, deleted integer)
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  ins integer;
  del integer;
BEGIN
  -- flow
  DELETE FROM search_documents d
   WHERE d.workspace_id = p_workspace AND d.kind = 'flow'
     AND NOT EXISTS (SELECT 1 FROM flows x WHERE x.id::text = d.entity_id);
  GET DIAGNOSTICS del = ROW_COUNT;
  PERFORM search_upsert_flow(x.id) FROM flows x
   WHERE x.workspace_id = p_workspace
     AND NOT EXISTS (SELECT 1 FROM search_documents d
                      WHERE d.workspace_id = p_workspace AND d.kind = 'flow'
                        AND d.entity_id = x.id::text);
  GET DIAGNOSTICS ins = ROW_COUNT;
  kind := 'flow'; inserted := ins; deleted := del; RETURN NEXT;

  -- agent
  DELETE FROM search_documents d
   WHERE d.workspace_id = p_workspace AND d.kind = 'agent'
     AND NOT EXISTS (SELECT 1 FROM agents x WHERE x.id::text = d.entity_id);
  GET DIAGNOSTICS del = ROW_COUNT;
  PERFORM search_upsert_agent(x.id) FROM agents x
   WHERE x.workspace_id = p_workspace
     AND NOT EXISTS (SELECT 1 FROM search_documents d
                      WHERE d.workspace_id = p_workspace AND d.kind = 'agent'
                        AND d.entity_id = x.id::text);
  GET DIAGNOSTICS ins = ROW_COUNT;
  kind := 'agent'; inserted := ins; deleted := del; RETURN NEXT;

  -- skill
  DELETE FROM search_documents d
   WHERE d.workspace_id = p_workspace AND d.kind = 'skill'
     AND NOT EXISTS (SELECT 1 FROM skills x WHERE x.id::text = d.entity_id);
  GET DIAGNOSTICS del = ROW_COUNT;
  PERFORM search_upsert_skill(x.id) FROM skills x
   WHERE x.workspace_id = p_workspace
     AND NOT EXISTS (SELECT 1 FROM search_documents d
                      WHERE d.workspace_id = p_workspace AND d.kind = 'skill'
                        AND d.entity_id = x.id::text);
  GET DIAGNOSTICS ins = ROW_COUNT;
  kind := 'skill'; inserted := ins; deleted := del; RETURN NEXT;

  -- template
  DELETE FROM search_documents d
   WHERE d.workspace_id = p_workspace AND d.kind = 'template'
     AND NOT EXISTS (SELECT 1 FROM templates x WHERE x.id::text = d.entity_id);
  GET DIAGNOSTICS del = ROW_COUNT;
  PERFORM search_upsert_template(x.id) FROM templates x
   WHERE x.workspace_id = p_workspace
     AND NOT EXISTS (SELECT 1 FROM search_documents d
                      WHERE d.workspace_id = p_workspace AND d.kind = 'template'
                        AND d.entity_id = x.id::text);
  GET DIAGNOSTICS ins = ROW_COUNT;
  kind := 'template'; inserted := ins; deleted := del; RETURN NEXT;
END $$;

-- Nothing but the triggers and these entry points calls the writers. The
-- engine runs the nightly reconcile; reindex is an owner (CLI) operation.
REVOKE EXECUTE ON FUNCTION search_delete(uuid, text, text),
                           search_upsert_flow(uuid), search_upsert_agent(uuid),
                           search_upsert_skill(uuid), search_upsert_template(uuid),
                           search_reindex(uuid, text), search_reconcile(uuid)
  FROM PUBLIC;
GRANT EXECUTE ON FUNCTION search_reconcile(uuid) TO tamtree_engine;

-- Backfill: every existing workspace, once.
DO $$
DECLARE
  w uuid;
BEGIN
  FOR w IN SELECT id FROM workspaces LOOP
    PERFORM set_config('app.workspace_id', w::text, true);
    PERFORM search_reindex(w);
  END LOOP;
  PERFORM set_config('app.workspace_id', '', true);
END $$;
