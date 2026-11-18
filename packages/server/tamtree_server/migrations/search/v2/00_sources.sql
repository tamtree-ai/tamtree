-- search-box S4: every indexed kind, its source table and which rows count.
--
-- `search_reindex` and `search_reconcile` loop over this instead of naming
-- each kind, so adding a kind is one row here plus its own file. `live` is a
-- predicate on the source row (aliased `x`): soft-deleted assets are not
-- searchable. It must stay in step with `SEARCH_KINDS` in `search_index.py`;
-- `test_search_index` checks the two agree.

CREATE FUNCTION search_sources() RETURNS TABLE (kind text, tbl text, live text)
  LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  VALUES ('flow',             'flows',             'TRUE'),
         ('agent',            'agents',            'TRUE'),
         ('skill',            'skills',            'TRUE'),
         ('template',         'templates',         'TRUE'),
         ('knowledge',        'knowledge_bases',   'TRUE'),
         ('persona',          'personas',          'TRUE'),
         ('credential',       'credentials',       'TRUE'),
         ('model',            'model_profiles',    'TRUE'),
         ('model_collection', 'model_collections', 'TRUE'),
         ('asset',            'assets',            'x.deleted_at IS NULL'),
         ('eval',             'eval_suites',       'TRUE'),
         ('policy',           'policies',          'TRUE')
$$;
