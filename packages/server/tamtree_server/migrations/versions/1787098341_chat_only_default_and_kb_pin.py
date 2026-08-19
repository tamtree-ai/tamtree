"""The workspace default becomes chat-only — phase B of
changes/2026-08-19-model-collections.

`model_profiles.is_default` has never carried a modality constraint, and four
callers fall back to it for work that is not chat (`memory_tools`,
`memories_api`, and the embed paths in `knowledge_retrieval` and
`knowledge_indexing`). When a workspace's default is a chat profile, every one of
them asks a chat model to produce an embedding. Migration 0076's docstring
already named the error that produces — "Unable to determine bedrock embedding
provider" — from this repo's own dev workspace.

The three statements here have to travel together, because each one repairs the
hole the previous one opens:

1. Clear `is_default` on any non-chat profile.
2. **Promote a replacement.** A workspace whose only default was an embedding
   profile now has none, and `resolve_profile(ws, None)` returning None makes
   `ExecutionContext.model_profile` raise `KeyError` — every run in that
   workspace fails, not just the embedding ones. The oldest chat profile takes
   over. A workspace with no chat profile at all is left without a default
   rather than promoting something that cannot chat.
3. **Pin every knowledge base that has already embedded something.** Phase B
   repoints the embed paths at the Embedding collection's head; a KB with
   `embed_profile = ''` currently rides the workspace default instead. Left
   alone, its next ingest resolves a different model, `guard_embedding_drift`
   fires and ingestion hard-fails — and on the query side
   (`knowledge_retrieval`, which has no drift guard at all) retrieval silently
   embeds into an unrelated space and returns plausible nonsense. Recording what
   each KB actually used freezes its behaviour before anything moves.

`knowledge_bases.embed_model` (0075) holds the `provider/model` string of the
last successful write, so step 3 matches that back to a profile name. A KB whose
`embed_model` is empty has never embedded — letting its fallback change is the
point of the exercise, and is safe. A KB that was embedded by a *chat* model
(the bug) pins to that chat model: its vectors are in that model's space, and
preserving a wrong-but-consistent state beats silently moving it.

**Memory vectors cannot be pinned.** `agent_memories` records no provenance, so
memory recall does follow the Embedding collection's head from here on. That is
acceptable and not a regression: phase A seeded the Embedding collection
`is_default DESC, created_at`, so a workspace whose default *was* an embedding
profile keeps that exact model as the head; and a workspace whose default was a
chat profile was already failing these calls outright, since a chat model cannot
serve `aembedding` at all.

Idempotent, and no DDL — three UPDATEs over existing rows — so `downgrade` is a
no-op: re-marking an embedding profile as the workspace default would restore a
bug, and re-blanking a KB's `embed_profile` would discard a fact that is now
load-bearing. `run_migration` is factored out so the tests can drive the real
SQL against the head schema without touching alembic version state (the pattern
`0015` established).
"""

from alembic import op
from sqlalchemy import text
from sqlalchemy.engine import Connection

revision = "1787098341"
down_revision = "1787097106"
branch_labels = None
depends_on = None

# 1. Only a chat model may be the workspace default.
_CLEAR_NON_CHAT_DEFAULT = """
UPDATE model_profiles SET is_default = false, updated_at = now()
 WHERE is_default AND modality <> 'chat'
"""

# 2. Give any workspace left without a default the oldest chat profile it has.
#    DISTINCT ON picks exactly one per workspace; the tie-break on id keeps it
#    deterministic when two profiles share a created_at.
_PROMOTE_REPLACEMENT = """
UPDATE model_profiles p
   SET is_default = true, updated_at = now()
 WHERE p.id IN (
   SELECT DISTINCT ON (q.workspace_id) q.id
     FROM model_profiles q
    WHERE q.modality = 'chat'
      AND NOT EXISTS (
        SELECT 1 FROM model_profiles d
         WHERE d.workspace_id = q.workspace_id AND d.is_default
      )
    ORDER BY q.workspace_id, q.created_at, q.id
 )
"""

# 3. Freeze the embedding model of every KB that has already written vectors.
#    Prefer the profile whose provider/model matches what was recorded; fall
#    back to the workspace default's name, which is what an unpinned KB resolved
#    to at the time. COALESCE's last arm leaves the column as it was when
#    neither matches — better an unchanged blank than a name pointing elsewhere.
_PIN_EMBEDDED_KNOWLEDGE_BASES = """
UPDATE knowledge_bases kb
   SET embed_profile = COALESCE(
         (SELECT p.name FROM model_profiles p
           WHERE p.workspace_id = kb.workspace_id
             AND p.provider || '/' || p.model = kb.embed_model
           ORDER BY p.created_at, p.id LIMIT 1),
         (SELECT p.name FROM model_profiles p
           WHERE p.workspace_id = kb.workspace_id AND p.is_default
           ORDER BY p.created_at, p.id LIMIT 1),
         '')
 WHERE kb.embed_profile = '' AND kb.embed_model <> ''
"""


def run_migration(bind: Connection) -> None:
    """Order matters: the pin in step 3 reads the default that step 2 settles."""
    bind.execute(text(_CLEAR_NON_CHAT_DEFAULT))
    bind.execute(text(_PROMOTE_REPLACEMENT))
    bind.execute(text(_PIN_EMBEDDED_KNOWLEDGE_BASES))


def upgrade() -> None:
    run_migration(op.get_bind())


def downgrade() -> None:
    """Deliberately empty — see the module docstring. Every statement above
    either removes a defect or records a fact that cannot be re-derived."""
