"""Index the remaining kinds.

Knowledge bases, personas, credentials (name and provider only, never the
secret), model profiles, model collections, assets, eval suites and policies
join `search_documents`, each kept current by its own triggers like the first search kinds'
kinds. `search_reindex` and `search_reconcile` now loop over one list,
`search_sources()`, instead of naming each kind. The SQL lives in
`migrations/search/v2/`; v1's files are left as they shipped.

Downgrade drops the new triggers and functions, deletes the new kinds' rows
(and any recents pointing at them), and restores v1's reindex/reconcile.
"""

import re
from pathlib import Path

from alembic import op

revision = "1795300000"
down_revision = "1795200000"
branch_labels = None
depends_on = None

_SEARCH = Path(__file__).resolve().parent.parent / "search"

_KINDS = (
    "knowledge",
    "persona",
    "credential",
    "model",
    "model_collection",
    "asset",
    "eval",
    "policy",
)

_TRIGGERS = (
    ("search_knowledge_ins_del", "knowledge_bases"),
    ("search_knowledge_upd", "knowledge_bases"),
    ("search_kb_documents_ins", "kb_documents"),
    ("search_kb_documents_del", "kb_documents"),
    ("search_kb_documents_upd", "kb_documents"),
    ("search_persona_ins_del", "personas"),
    ("search_persona_upd", "personas"),
    ("search_credential_ins_del", "credentials"),
    ("search_credential_upd", "credentials"),
    ("search_model_ins_del", "model_profiles"),
    ("search_model_upd", "model_profiles"),
    ("search_model_collection_ins_del", "model_collections"),
    ("search_model_collection_upd", "model_collections"),
    ("search_asset_ins_del", "assets"),
    ("search_asset_upd", "assets"),
    ("search_eval_ins_del", "eval_suites"),
    ("search_eval_upd", "eval_suites"),
    ("search_policy_ins_del", "policies"),
    ("search_policy_upd", "policies"),
)

_FUNCTIONS = (
    "search_knowledge_trg()",
    "search_kb_documents_trg()",
    "search_kb_document_retitle_trg()",
    "search_upsert_knowledge(uuid)",
    "search_persona_trg()",
    "search_upsert_persona(uuid)",
    "search_credential_trg()",
    "search_upsert_credential(uuid)",
    "search_model_trg()",
    "search_upsert_model(uuid)",
    "search_model_collection_trg()",
    "search_upsert_model_collection(uuid)",
    "search_asset_trg()",
    "search_upsert_asset(uuid)",
    "search_eval_trg()",
    "search_upsert_eval(uuid)",
    "search_policy_trg()",
    "search_upsert_policy(uuid)",
)


# Copied from 1795100000: a migration imports nothing from its neighbours.
def split_statements(sql: str) -> list[str]:
    """Split a SQL file into statements: asyncpg prepares each `execute`, and
    a prepared statement holds one command. A statement ends at a `;` closing
    a line outside a `$$` body; whole-line `--` comments are dropped first, so
    a comment that ends in `;` splits nothing."""
    statements: list[str] = []
    current: list[str] = []
    in_body = False
    for line in sql.splitlines():
        if not in_body and line.lstrip().startswith("--"):
            continue
        current.append(line)
        if line.count("$$") % 2 == 1:
            in_body = not in_body
        if not in_body and line.rstrip().endswith(";"):
            statement = "\n".join(current).strip().removesuffix(";").strip()
            if statement:
                statements.append(statement)
            current = []
    tail = "\n".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def upgrade() -> None:
    for path in sorted((_SEARCH / "v2").glob("*.sql")):
        for statement in split_statements(path.read_text(encoding="utf-8")):
            op.execute(statement)


def downgrade() -> None:
    kinds = ", ".join(f"'{k}'" for k in _KINDS)
    op.execute(f"DELETE FROM recent_items WHERE kind IN ({kinds})")
    op.execute(f"DELETE FROM search_documents WHERE kind IN ({kinds})")
    for trigger, table in _TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {trigger} ON {table}")
    # v1's maintenance, re-created over v2's; its backfill re-runs, harmlessly.
    v1 = (_SEARCH / "v1" / "90_maintenance.sql").read_text(encoding="utf-8")
    v1 = re.sub(r"\bCREATE FUNCTION\b", "CREATE OR REPLACE FUNCTION", v1)
    for statement in split_statements(v1):
        op.execute(statement)
    for function in _FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}")
    op.execute("DROP FUNCTION IF EXISTS search_sources()")
