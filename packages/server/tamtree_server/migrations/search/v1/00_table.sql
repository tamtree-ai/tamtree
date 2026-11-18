-- search-box S1: the global search index (`search_documents`).
--
-- One row per searchable thing. The database keeps it filled itself: every
-- source table has a trigger (one file per kind beside this one) that rewrites
-- the row in the same transaction as the write, whichever code path made it.
-- Only stable display fields live here; live details (last run, sparkline)
-- are batched at query time and never stored.
--
-- Applied files are immutable: a change to a kind's text-building ships as a
-- new migration that runs a `v2/<kind>.sql` with CREATE OR REPLACE.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE search_documents (
  workspace_id uuid        NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
  kind         text        NOT NULL,           -- registry key: 'flow' | 'agent' | 'skill' | 'template'
  entity_id    text        NOT NULL,
  title        text        NOT NULL,
  subtitle     text,
  keywords     text,                           -- step names, node types, tags, skill names
  body         text,                           -- description; capped at 2000 chars by the writers
  url          text        NOT NULL,
  meta         jsonb       NOT NULL DEFAULT '{}'::jsonb,
  -- The project is joined through folders at query time, so moving a folder
  -- to another project needs no reindex.
  folder_id    uuid,
  updated_at   timestamptz NOT NULL,
  tsv tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('simple',  coalesce(title, '')),    'A')
     || setweight(to_tsvector('simple',  coalesce(keywords, '')), 'B')
     || setweight(to_tsvector('english', coalesce(body, '')),     'C')) STORED,
  PRIMARY KEY (workspace_id, kind, entity_id)
);

CREATE INDEX search_documents_title_trgm ON search_documents USING gin (title gin_trgm_ops);
CREATE INDEX search_documents_tsv        ON search_documents USING gin (tsv);
CREATE INDEX search_documents_recent     ON search_documents (workspace_id, updated_at DESC);

ALTER TABLE search_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE search_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON search_documents USING
  (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid);

-- Runtime roles read only. Every write goes through the SECURITY DEFINER
-- functions below, so a role with a column-scoped grant on `flows` (the
-- engine) still keeps the index current without holding a write grant here.
GRANT SELECT ON search_documents TO tamtree_app, tamtree_engine;

-- Normalise an identifier-ish token for matching: `tamtree.gmail_trigger` and
-- `build_report_pdf` become `gmail trigger` and `build report pdf`.
CREATE FUNCTION search_words(p text) RETURNS text
  LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT nullif(btrim(regexp_replace(regexp_replace(coalesce(p, ''), '^tamtree\.', ''),
                                     '[._-]+', ' ', 'g')), '')
$$;

CREATE FUNCTION search_delete(p_workspace uuid, p_kind text, p_entity_id text) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  DELETE FROM search_documents
   WHERE workspace_id = p_workspace AND kind = p_kind AND entity_id = p_entity_id
$$;
