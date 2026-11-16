-- Kind 'agent'. The text sits in three places: the agents row, its active
-- version, and the skills attached to that version. The row is rebuilt from
-- the agent id, so every table that changes calls the same function.

CREATE FUNCTION search_upsert_agent(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT a.workspace_id, 'agent', a.id::text,
         a.name,
         'Agent · ' || count(s.id) || CASE WHEN count(s.id) = 1 THEN ' skill' ELSE ' skills' END,
         nullif(string_agg(s.name, ' ' ORDER BY ask.attach_order), ''),
         left(concat_ws(E'\n', nullif(a.description, ''), nullif(av.instructions, '')), 2000),
         '/agents/' || a.id,
         jsonb_strip_nulls(jsonb_build_object(
           'skills', count(s.id),
           'model_tier', av.model_tier,
           'model_profile_id', av.model_profile_id,
           'version', av.version)),
         a.updated_at
    FROM agents a
    LEFT JOIN agent_versions av  ON av.id = a.active_version_id
    LEFT JOIN agent_skills   ask ON ask.agent_version_id = av.id
    LEFT JOIN skill_versions sv  ON sv.id = ask.skill_version_id
    LEFT JOIN skills         s   ON s.id = sv.skill_id
   WHERE a.id = p_id
   GROUP BY a.id, av.id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_agent_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'agent', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_agent(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_agent_ins_del AFTER INSERT OR DELETE ON agents
  FOR EACH ROW EXECUTE FUNCTION search_agent_trg();
CREATE TRIGGER search_agent_upd AFTER UPDATE OF name, description, active_version_id ON agents
  FOR EACH ROW
  WHEN (OLD.name              IS DISTINCT FROM NEW.name
     OR OLD.description       IS DISTINCT FROM NEW.description
     OR OLD.active_version_id IS DISTINCT FROM NEW.active_version_id)
  EXECUTE FUNCTION search_agent_trg();

-- Skills attached or detached on a version. Statement-level with a transition
-- table, so attaching 8 skills in one INSERT rebuilds the agent once. Only the
-- active version counts: a draft version's skills are not what the agent uses.
CREATE FUNCTION search_agent_skills_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_agent(a.id)
     FROM (SELECT DISTINCT agent_version_id FROM changed) c
     JOIN agents a ON a.active_version_id = c.agent_version_id;
  RETURN NULL;
END $$;

CREATE TRIGGER search_agent_skills_ins AFTER INSERT ON agent_skills
  REFERENCING NEW TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_agent_skills_trg();
CREATE TRIGGER search_agent_skills_del AFTER DELETE ON agent_skills
  REFERENCING OLD TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_agent_skills_trg();
