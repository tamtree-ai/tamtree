"""Saved test questions for a knowledge base (knowledge indexing 4.7).

A question someone wants this knowledge base to keep answering, and the
document that should come back for it. Running the set reports how often
that document is the top result and how often it is in the top k, for one
search configuration or two side by side. This is Tamtree's own
configuration, written by a person, not knowledge content: no passage text is
kept, only the question and which document should answer it (ADR 0032).

The expected document is `ON DELETE SET NULL`: deleting the document leaves
the question, which then says it has nothing to expect until someone picks
another. Additive; the previous release never reads it.
"""

from alembic import op

revision = "1796400000"
down_revision = "1796300000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE kb_test_questions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          question text NOT NULL CHECK (length(question) BETWEEN 1 AND 2000),
          expected_document_id uuid REFERENCES kb_documents(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX kb_test_questions_kb_idx ON kb_test_questions (kb_id, created_at)")
    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE kb_test_questions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_test_questions FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON kb_test_questions USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON kb_test_questions TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_test_questions")
