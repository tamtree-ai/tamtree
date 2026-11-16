-- Kind 'skill', and the cascade: renaming a skill re-keys every agent that
-- lists it, or the old name would keep matching those agents.

CREATE FUNCTION search_upsert_skill(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT s.workspace_id, 'skill', s.id::text,
         s.name,
         'Skill',
         search_words(s.name),
         left(nullif(sv.description, ''), 2000),
         '/skills/' || s.id,
         jsonb_strip_nulls(jsonb_build_object(
           'scan_status', sv.scan_status,
           'version', sv.version)),
         s.updated_at
    FROM skills s
    LEFT JOIN skill_versions sv ON sv.id = s.active_version_id
   WHERE s.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_skill_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    -- Agents lose the skill through the agent_skills cascade, whose
    -- statement trigger rebuilds them.
    PERFORM search_delete(OLD.workspace_id, 'skill', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_skill(NEW.id);
  IF TG_OP = 'UPDATE' AND OLD.name IS DISTINCT FROM NEW.name THEN
    PERFORM search_upsert_agent(a.id)
       FROM agents a
       JOIN agent_skills ask  ON ask.agent_version_id = a.active_version_id
       JOIN skill_versions sv ON sv.id = ask.skill_version_id
      WHERE sv.skill_id = NEW.id;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER search_skill_ins_del AFTER INSERT OR DELETE ON skills
  FOR EACH ROW EXECUTE FUNCTION search_skill_trg();
CREATE TRIGGER search_skill_upd AFTER UPDATE OF name, active_version_id ON skills
  FOR EACH ROW
  WHEN (OLD.name IS DISTINCT FROM NEW.name
     OR OLD.active_version_id IS DISTINCT FROM NEW.active_version_id)
  EXECUTE FUNCTION search_skill_trg();
