"""P3.1-P3.3 (D-K3, D-K4, and the document half of D-K7's metadata): chunking
strategy, neighbor radius, and per-document title + tags.

One migration for three tasks, which the phase file asks for by name ("same
one") and the branch's own history argues for independently: this subproject has
had a migration number collide with another branch once already, and every extra
file is another chance to repeat it.

Four columns, every one additive with a default (BC2), and every one chosen so
that a knowledge base nobody touches behaves exactly as it did (BC1):

- `chunk_strategy` defaults to `auto`, which resolves to `heading` for markdown
  and HTML and `fixed` for everything else — so it is *not* what existing
  documents were chunked with. That is safe only because chunking is never
  retroactive: chunks are rewritten by reingest and reindex, both user-initiated.
  An untouched KB keeps the chunks it has, and the new strategy applies the next
  time the user asks for one.
- `retriever_neighbor_radius` defaults to 0 — no expansion, which is the
  behaviour there has never been an alternative to. Unlike the chunk strategy
  this one *is* read on every search, so the default has to be the identity, and
  0 is it.
- `kb_documents.title` defaults to `''`, meaning "nothing extracted yet". Empty
  rather than backfilled from `uri`: the UI already falls back to the uri when
  the title is blank, and copying it into the column would turn a fallback into
  a stored fact that a later reingest could not tell apart from a real title.
- `kb_documents.tags` defaults to `'[]'`. jsonb rather than `text[]` for the
  containment operator: `@>` on jsonb is what makes `{"tags": ["billing"]}`
  match a document tagged billing *and* three other things, which is exactly
  what a tag filter means and what a `text[]` equality would get wrong.

The CHECK constraints name the platform's own closed vocabularies (four
strategies, a radius of 0-2), never a vendor (BC5).

No index on `tags`. Tag filtering happens against `kb_chunks.metadata`, where
the document's tags are copied at upsert and where 0013's jsonb index already
serves it; `kb_documents.tags` is read on rows already being fetched by kb_id.
A GIN index here would be maintained for a query nobody runs.
"""

from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None

_STRATEGIES = ("auto", "heading", "fixed", "whole")


def upgrade() -> None:
    values = ", ".join(f"'{strategy}'" for strategy in _STRATEGIES)
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN chunk_strategy text NOT NULL DEFAULT 'auto'"
        " CONSTRAINT knowledge_bases_chunk_strategy_check"
        f" CHECK (chunk_strategy IN ({values}))"
    )
    op.execute(
        "ALTER TABLE knowledge_bases"
        " ADD COLUMN retriever_neighbor_radius int NOT NULL DEFAULT 0"
        " CONSTRAINT knowledge_bases_retriever_neighbor_radius_check"
        " CHECK (retriever_neighbor_radius >= 0 AND retriever_neighbor_radius <= 2)"
    )
    op.execute("ALTER TABLE kb_documents ADD COLUMN title text NOT NULL DEFAULT ''")
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN tags jsonb NOT NULL DEFAULT '[]'::jsonb"
        " CONSTRAINT kb_documents_tags_is_array CHECK (jsonb_typeof(tags) = 'array')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS tags")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS title")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS retriever_neighbor_radius")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS chunk_strategy")
