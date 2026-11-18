-- Kind 'knowledge' (knowledge bases). The body is the description plus the
-- titles of the first 100 top-level documents, so "the Q3 pricing deck" finds
-- the base it was ingested into. A restricted base (G2: per-document
-- permissions from the source system) never indexes its document titles; a
-- title can say more than the reader is allowed to know. The document count
-- is a live detail, read at query time: storing it would rewrite the row on
-- every ingested document.

CREATE FUNCTION search_upsert_knowledge(p_id uuid) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO search_documents
         (workspace_id, kind, entity_id, title, subtitle, keywords, body, url, meta, updated_at)
  SELECT k.workspace_id, 'knowledge', k.id::text,
         k.name,
         'Knowledge base',
         nullif(concat_ws(' ', search_words(k.backing), search_words(k.provider),
                          search_words(k.vector_store)), ''),
         left(nullif(concat_ws(' · ',
           nullif(k.description, ''),
           CASE WHEN NOT k.restricted THEN
             (SELECT string_agg(d.title, ' · ' ORDER BY d.created_at, d.id)
                FROM (SELECT title, created_at, id FROM kb_documents
                       WHERE kb_id = k.id AND parent_document_id IS NULL
                         AND nullif(title, '') IS NOT NULL
                       ORDER BY created_at, id
                       LIMIT 100) d)
           END), ''), 2000),
         '/knowledge/' || k.id,
         jsonb_strip_nulls(jsonb_build_object(
           'status', k.status,
           'backing', k.backing,
           'restricted', k.restricted,
           'last_synced_at', k.last_synced_at)),
         k.updated_at
    FROM knowledge_bases k
   WHERE k.id = p_id
  ON CONFLICT (workspace_id, kind, entity_id) DO UPDATE
     SET title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, keywords = EXCLUDED.keywords,
         body = EXCLUDED.body, url = EXCLUDED.url, meta = EXCLUDED.meta,
         updated_at = EXCLUDED.updated_at
$$;

CREATE FUNCTION search_knowledge_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM search_delete(OLD.workspace_id, 'knowledge', OLD.id::text);
    RETURN OLD;
  END IF;
  PERFORM search_upsert_knowledge(NEW.id);
  RETURN NEW;
END $$;

CREATE TRIGGER search_knowledge_ins_del AFTER INSERT OR DELETE ON knowledge_bases
  FOR EACH ROW EXECUTE FUNCTION search_knowledge_trg();
-- Retriever tuning, drafts and pipeline edits change nothing searchable.
CREATE TRIGGER search_knowledge_upd AFTER UPDATE ON knowledge_bases
  FOR EACH ROW
  WHEN (OLD.name           IS DISTINCT FROM NEW.name
     OR OLD.description    IS DISTINCT FROM NEW.description
     OR OLD.restricted     IS DISTINCT FROM NEW.restricted
     OR OLD.status         IS DISTINCT FROM NEW.status
     OR OLD.backing        IS DISTINCT FROM NEW.backing
     OR OLD.provider       IS DISTINCT FROM NEW.provider
     OR OLD.vector_store   IS DISTINCT FROM NEW.vector_store
     OR OLD.last_synced_at IS DISTINCT FROM NEW.last_synced_at)
  EXECUTE FUNCTION search_knowledge_trg();

-- Documents added, removed or retitled. Statement-level, so a bulk ingest
-- rebuilds each base once. Status and chunk updates (the ingest stages) do
-- not fire it: only a retitle does (below).
CREATE FUNCTION search_kb_documents_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_knowledge(c.kb_id)
     FROM (SELECT DISTINCT kb_id FROM changed WHERE parent_document_id IS NULL) c;
  RETURN NULL;
END $$;

CREATE TRIGGER search_kb_documents_ins AFTER INSERT ON kb_documents
  REFERENCING NEW TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_kb_documents_trg();
CREATE TRIGGER search_kb_documents_del AFTER DELETE ON kb_documents
  REFERENCING OLD TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION search_kb_documents_trg();

-- A retitle. Postgres allows no transition table on a column-filtered trigger,
-- and retitles are rare, so this one is per row.
CREATE FUNCTION search_kb_document_retitle_trg() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM search_upsert_knowledge(NEW.kb_id);
  RETURN NULL;
END $$;

CREATE TRIGGER search_kb_documents_upd AFTER UPDATE OF title ON kb_documents
  FOR EACH ROW
  WHEN (OLD.title IS DISTINCT FROM NEW.title AND NEW.parent_document_id IS NULL)
  EXECUTE FUNCTION search_kb_document_retitle_trg();
