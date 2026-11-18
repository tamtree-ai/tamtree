-- Kind 'flow' (workflows). Everything comes from the flows row, its folder
-- (and that folder's project, for the breadcrumb) and its tags.

CREATE FUNCTION search_upsert_flow(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta,
          folder_id, updated_at)
  SELECT f.workspace_id, 'flow', f.id::text,
         f.name,
         CASE WHEN fo.id IS NULL THEN NULL
              ELSE concat_ws(' › ', p.name, fo.name) END,
         nullif(concat_ws(' ',
           (SELECT string_agg(concat_ws(' ', search_words(n->>'id'), search_words(n->>'type')), ' ')
              FROM jsonb_array_elements(
                     CASE WHEN jsonb_typeof(f.draft_definition->'nodes') = 'array'
                          THEN f.draft_definition->'nodes' ELSE '[]'::jsonb END) n),
           (SELECT string_agg(t.name, ' ' ORDER BY t.name)
              FROM flow_tags ft JOIN tags t ON t.id = ft.tag_id
             WHERE ft.flow_id = f.id)), ''),
         left(f.description, 2000),
         '/flows/' || f.id || '/edit',
         jsonb_strip_nulls(jsonb_build_object(
           'flow_type', f.flow_type,
           'live', f.is_active,
           'published', f.active_version_id IS NOT NULL,
           'trigger', (SELECT n->>'type'
                         FROM jsonb_array_elements(
                                CASE WHEN jsonb_typeof(f.draft_definition->'nodes') = 'array'
                                     THEN f.draft_definition->'nodes' ELSE '[]'::jsonb END) n
                        WHERE n->>'type' LIKE '%trigger%'
                        LIMIT 1),
           'node_types', (SELECT jsonb_agg(n->>'type')
                            FROM (SELECT n FROM jsonb_array_elements(
                                    CASE WHEN jsonb_typeof(f.draft_definition->'nodes') = 'array'
                                         THEN f.draft_definition->'nodes' ELSE '[]'::jsonb END) n
                                  LIMIT 6) first_six))),
         f.folder_id,
         f.updated_at
    FROM flows f
    LEFT JOIN folders fo ON fo.id = f.folder_id
    LEFT JOIN projects p ON p.id = fo.project_id
   WHERE f.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         folder_id = EXCLUDED.folder_id, updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_flow_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'flow', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_flow(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_flow_ins_del AFTER INSERT OR DELETE ON flows
  FOR EACH ROW EXECUTE FUNCTION search_flow_trg();

-- The WHEN clause is the cost control: a run, a lock or an `updated_at` bump
-- changes nothing searchable, so it never touches the search row.
CREATE TRIGGER search_flow_upd AFTER UPDATE ON flows
  FOR EACH ROW
  WHEN (OLD.name              IS DISTINCT FROM NEW.name
     OR OLD.description       IS DISTINCT FROM NEW.description
     OR OLD.folder_id         IS DISTINCT FROM NEW.folder_id
     OR OLD.is_active         IS DISTINCT FROM NEW.is_active
     OR OLD.active_version_id IS DISTINCT FROM NEW.active_version_id
     OR OLD.flow_type         IS DISTINCT FROM NEW.flow_type
     OR OLD.draft_definition  IS DISTINCT FROM NEW.draft_definition)
  EXECUTE FUNCTION search_flow_trg();

-- Tags attached or detached. Statement-level, so tagging 20 flows in one
-- statement rebuilds each flow once.
CREATE FUNCTION search_flow_tags_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_flow(c.flow_id) FROM (SELECT DISTINCT flow_id FROM changed) c;
  RETURN NULL;
END $$;

CREATE TRIGGER search_flow_tags_ins AFTER INSERT ON flow_tags
  REFERENCING NEW TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_flow_tags_trg();
CREATE TRIGGER search_flow_tags_del AFTER DELETE ON flow_tags
  REFERENCING OLD TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_flow_tags_trg();

-- A tag renamed: every flow carrying it re-keys.
CREATE FUNCTION search_tag_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_flow(ft.flow_id) FROM flow_tags ft WHERE ft.tag_id = NEW.id;
  RETURN NEW;
END $$;

CREATE TRIGGER search_tag_upd AFTER UPDATE OF name ON tags
  FOR EACH ROW WHEN (OLD.name IS DISTINCT FROM NEW.name) EXECUTE FUNCTION search_tag_trg();

-- A folder renamed or moved to another project: its flows' breadcrumb changes.
CREATE FUNCTION search_folder_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_flow(f.id) FROM flows f WHERE f.folder_id = NEW.id;
  RETURN NEW;
END $$;

CREATE TRIGGER search_folder_upd AFTER UPDATE OF name, project_id ON folders
  FOR EACH ROW
  WHEN (OLD.name IS DISTINCT FROM NEW.name OR OLD.project_id IS DISTINCT FROM NEW.project_id)
  EXECUTE FUNCTION search_folder_trg();

CREATE FUNCTION search_project_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_flow(f.id)
     FROM flows f JOIN folders fo ON fo.id = f.folder_id
    WHERE fo.project_id = NEW.id;
  RETURN NEW;
END $$;

CREATE TRIGGER search_project_upd AFTER UPDATE OF name ON projects
  FOR EACH ROW WHEN (OLD.name IS DISTINCT FROM NEW.name) EXECUTE FUNCTION search_project_trg();
