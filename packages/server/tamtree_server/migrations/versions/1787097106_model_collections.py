"""Model collections (WS3, §5) — phase A of changes/2026-08-19-model-collections.

`routing_rules` (0020) already *was* a model collection: a named, ordered,
workspace-scoped list of model profiles with cascade semantics. It was just
locked to a fixed three-value enum. This generalizes it.

- `model_collections` — a named, ordered group of model profiles. `slug` is the
  stable identifier: it is what `agent_versions.model_tier` and opaque flow-JSON
  params store, so it is generated once and never changes (D6) — `name` is the
  editable label. `builtin` marks the two predefined collections (`composer`,
  `embedding`) that cannot be deleted; NULL is an ordinary, user-deletable one,
  which is what the three migrated tiers become (D1). `modality` mirrors
  `model_profiles.modality` (0076) and constrains what may join: without it a
  chat profile lands in the Embedding collection and reproduces the exact bug
  this feature exists to fix.
- `model_collection_members` — membership by **profile id**, not by name (D5).
  0020's own docstring conceded that a rule "survives a profile rename only as
  much as the profile name is stable"; in practice a rename silently emptied
  every rule referencing it, with no error anywhere, and dead names accumulated
  forever. An FK with ON DELETE CASCADE makes both self-healing.
  `position` is the cascade order **and** the default: position 0 is the
  collection's default model (D2). One truth, no second column to keep in sync.
  There is deliberately no UNIQUE (collection_id, position) — reordering would
  need a deferrable constraint, and the API always rewrites the whole ordered
  list in one transaction, exactly as `PUT /api/routing-rules/{tier}` already
  did.

`agent_versions.model_tier` keeps its name and loses its CHECK: the values widen
from the three-tier enum to an arbitrary collection slug (D3). The field name is
frozen by `architecture.md:1879` (a normative key of the persisted crew
definition) and by the frozen flow format, so only the values move. No FK from
that column to `model_collections.slug`: version rows are immutable history, a
collection delete must not fail because a two-year-old version references it,
and the resolver already tolerates an unresolvable slug by falling back.

`routing_rules` is **not** dropped here. It stays populated but unread for one
release so an app rollback mid-deploy finds it intact; `/api/routing-rules`
becomes a thin shim over these tables (task A3). The DROP is a later revision.

Not in this migration, deliberately: the chat-only workspace default and the
knowledge-base embed pin. Those are phase B and must land together, because
clearing a default without promoting a replacement leaves workspaces with none
and fails every run.

Grants follow `model_profiles`: `tamtree_app` (the API) owns CRUD; the worker
roles SELECT, because `PostgresModelResolver` resolves a route at model-call
time on the worker.
"""

from alembic import op

revision = "1787097106"
down_revision = "0091"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)

_TABLES = ("model_collections", "model_collection_members")

_TIER_DESCRIPTIONS = {
    "fast": "Cheapest and quickest. Good for drafting, classifying and routine steps.",
    "balanced": "The everyday default — sensible quality without the top-tier price.",
    "deep": "The strongest models, for work where the answer has to be right.",
}


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE model_collections (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          slug text NOT NULL
            CONSTRAINT model_collections_slug_check
            CHECK (slug ~ '^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$'),
          name text NOT NULL,
          description text NOT NULL DEFAULT '',
          builtin text
            CONSTRAINT model_collections_builtin_check
            CHECK (builtin IS NULL OR builtin IN ('composer', 'embedding')),
          modality text NOT NULL DEFAULT 'chat'
            CONSTRAINT model_collections_modality_check
            CHECK (modality IN ('chat', 'embedding', 'rerank')),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, slug)
        )
        """
    )
    op.execute(
        "CREATE INDEX model_collections_workspace_id_idx ON model_collections (workspace_id)"
    )
    # At most one collection per builtin kind per workspace. Partial, because
    # ordinary collections all carry NULL and must not collide with each other.
    op.execute(
        "CREATE UNIQUE INDEX model_collections_builtin_idx"
        " ON model_collections (workspace_id, builtin) WHERE builtin IS NOT NULL"
    )

    op.execute(
        """
        CREATE TABLE model_collection_members (
          collection_id uuid NOT NULL REFERENCES model_collections(id) ON DELETE CASCADE,
          profile_id uuid NOT NULL REFERENCES model_profiles(id) ON DELETE CASCADE,
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          position int NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (collection_id, profile_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX model_collection_members_order_idx"
        " ON model_collection_members (collection_id, position)"
    )
    op.execute(
        "CREATE INDEX model_collection_members_profile_idx"
        " ON model_collection_members (workspace_id, profile_id)"
    )

    for table in _TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")
        op.execute(f"GRANT SELECT ON {table} TO tamtree_engine, tamtree_ai")

    _backfill_tiers()
    _seed_builtins()
    _seed_embedding_members()
    _seed_composer_member()

    # D3: the values widen to an arbitrary collection slug. Nothing replaces the
    # CHECK — an unknown slug is a runtime fallback, not a write error, and the
    # API validates against live collections where it can (task C2).
    op.execute(
        "ALTER TABLE agent_versions DROP CONSTRAINT IF EXISTS agent_versions_model_tier_check"
    )


def _backfill_tiers() -> None:
    """The three tiers become ordinary, deletable collections (D1), keeping
    their slugs so every `model_tier` already stored on an agent version or in a
    flow definition keeps resolving."""
    for tier, description in _TIER_DESCRIPTIONS.items():
        op.execute(
            "INSERT INTO model_collections (workspace_id, slug, name, description, modality)"
            " SELECT DISTINCT r.workspace_id, :slug, :name, :description, 'chat'"
            "   FROM routing_rules r WHERE r.tier = :slug"
            " ON CONFLICT (workspace_id, slug) DO NOTHING".replace(":slug", f"'{tier}'")
            .replace(":name", f"'{tier.capitalize()}'")
            .replace(":description", f"'{description}'")
        )

    # WITH ORDINALITY preserves the array order; names that no longer resolve to
    # a profile are dropped by the inner join — exactly what
    # `_route_profile_names` + `resolve_profile` did at run time, so this is
    # behaviour-preserving rather than lossy.
    #
    # `position` is then re-derived with row_number() rather than reusing `ord`,
    # so it stays **dense**. Reusing the array index would leave a hole wherever
    # a name was dropped, and a hole at the head is not cosmetic: position 0
    # would not exist at all, and every "the collection's default" lookup keys
    # off the first position (D2). Renumbering makes the invariant structural
    # instead of something each reader has to defend against.
    op.execute(
        """
        INSERT INTO model_collection_members (collection_id, profile_id, workspace_id, position)
        SELECT resolved.collection_id, resolved.profile_id, resolved.workspace_id,
               row_number() OVER (PARTITION BY resolved.collection_id ORDER BY resolved.ord) - 1
          FROM (
            SELECT c.id AS collection_id, p.id AS profile_id, c.workspace_id, n.ord
              FROM routing_rules r
              JOIN model_collections c
                ON c.workspace_id = r.workspace_id AND c.slug = r.tier
              CROSS JOIN LATERAL unnest(r.profile_names) WITH ORDINALITY AS n(name, ord)
              JOIN model_profiles p
                ON p.workspace_id = r.workspace_id AND p.name = n.name
          ) AS resolved
        ON CONFLICT DO NOTHING
        """
    )


def _seed_builtins() -> None:
    """Every workspace gets both builtins, not only those that had a routing
    rule. The API re-ensures them lazily (`_ensure_builtins`) for workspaces
    created after this migration."""
    op.execute(
        """
        INSERT INTO model_collections (workspace_id, slug, name, description, builtin, modality)
        SELECT w.id, 'composer', 'Composer',
               'The model the workflow composer thinks with.',
               'composer', 'chat'
          FROM workspaces w
        ON CONFLICT (workspace_id, slug) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO model_collections (workspace_id, slug, name, description, builtin, modality)
        SELECT w.id, 'embedding', 'Embedding',
               'The model used to turn text into vectors for knowledge and memory.',
               'embedding', 'embedding'
          FROM workspaces w
        ON CONFLICT (workspace_id, slug) DO NOTHING
        """
    )


def _seed_embedding_members() -> None:
    """Seed the Embedding collection with the workspace's embedding profiles,
    **`is_default DESC, created_at` first**.

    That ordering is the no-drift guarantee. Phase B points memory and knowledge
    embedding at this collection's head instead of the workspace default; seeding
    the former default first means any workspace whose default *was* an embedding
    profile keeps embedding with the same model, so existing vectors stay in the
    space they were written in. (A workspace whose default was a chat profile was
    already failing these calls outright — a chat model cannot serve `aembedding`
    — so there is nothing there to preserve.)"""
    op.execute(
        """
        INSERT INTO model_collection_members (collection_id, profile_id, workspace_id, position)
        SELECT c.id, ranked.id, c.workspace_id, ranked.rn - 1
          FROM model_collections c
          JOIN LATERAL (
            SELECT p.id,
                   row_number() OVER (ORDER BY p.is_default DESC, p.created_at, p.id) AS rn
              FROM model_profiles p
             WHERE p.workspace_id = c.workspace_id AND p.modality = 'embedding'
          ) AS ranked ON true
         WHERE c.builtin = 'embedding'
        ON CONFLICT DO NOTHING
        """
    )


def _seed_composer_member() -> None:
    """Seed the Composer collection with exactly the profile
    `composer_api._resolve_profile_name` resolves to today (`is_default DESC,
    name LIMIT 1` over chat profiles), so no workspace's composer changes model
    on upgrade."""
    op.execute(
        """
        INSERT INTO model_collection_members (collection_id, profile_id, workspace_id, position)
        SELECT c.id, chosen.id, c.workspace_id, 0
          FROM model_collections c
          JOIN LATERAL (
            SELECT p.id FROM model_profiles p
             WHERE p.workspace_id = c.workspace_id AND p.modality = 'chat'
             ORDER BY p.is_default DESC, p.name
             LIMIT 1
          ) AS chosen ON true
         WHERE c.builtin = 'composer'
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE agent_versions"
        " ADD CONSTRAINT agent_versions_model_tier_check"
        " CHECK (model_tier IS NULL OR model_tier IN ('fast', 'balanced', 'deep'))"
        " NOT VALID"
    )
    op.execute("DROP TABLE IF EXISTS model_collection_members")
    op.execute("DROP TABLE IF EXISTS model_collections")
