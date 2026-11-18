"""search-box S1: the global search index, kept current by Postgres triggers.

`search_documents` holds one row per searchable thing (flows, agents, skills,
workspace templates), matched by `pg_trgm` on the title and a weighted
`tsvector` over title, keywords and body. The server writes with SQLAlchemy
Core from many modules (studio, `/v1`, MCP, template install, git sync, seed),
so no Python hook would see every write: an AFTER trigger on each source table
rewrites the row in the same transaction instead. A rolled-back write leaves no
row behind; a committed one is searchable at once.

The writers are SECURITY DEFINER because the studio control plane runs as
`tamtree_engine`, which holds only column-scoped grants on `flows`; the runtime
roles get SELECT on the index and nothing else. The SQL lives in one file per
kind under `migrations/search/v1/` and is applied in name order, then every
existing workspace is backfilled. Those files are immutable once shipped: a
change is a later migration running `v2/<kind>.sql`.

`pg_trgm` is contrib and ships in the stock image, like `vector` and `citext`.
"""

from pathlib import Path

from alembic import op

revision = "1795100000"
down_revision = "1794900000"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).resolve().parent.parent / "search" / "v1"

_TRIGGERS = (
    ("search_flow_ins_del", "flows"),
    ("search_flow_upd", "flows"),
    ("search_flow_tags_ins", "flow_tags"),
    ("search_flow_tags_del", "flow_tags"),
    ("search_tag_upd", "tags"),
    ("search_folder_upd", "folders"),
    ("search_project_upd", "projects"),
    ("search_agent_ins_del", "agents"),
    ("search_agent_upd", "agents"),
    ("search_agent_skills_ins", "agent_skills"),
    ("search_agent_skills_del", "agent_skills"),
    ("search_skill_ins_del", "skills"),
    ("search_skill_upd", "skills"),
    ("search_template_ins_del", "templates"),
    ("search_template_upd", "templates"),
)

_FUNCTIONS = (
    "search_reconcile(uuid)",
    "search_reindex(uuid, text)",
    "search_template_trg()",
    "search_upsert_template(uuid)",
    "search_skill_trg()",
    "search_upsert_skill(uuid)",
    "search_agent_skills_trg()",
    "search_agent_trg()",
    "search_upsert_agent(uuid)",
    "search_project_trg()",
    "search_folder_trg()",
    "search_tag_trg()",
    "search_flow_tags_trg()",
    "search_flow_trg()",
    "search_upsert_flow(uuid)",
    "search_delete(uuid, text, text)",
    "search_words(text)",
)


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
    for path in sorted(_SQL_DIR.glob("*.sql")):
        for statement in split_statements(path.read_text(encoding="utf-8")):
            op.execute(statement)


def downgrade() -> None:
    for trigger, table in _TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {trigger} ON {table}")
    for function in _FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}")
    op.execute("DROP TABLE IF EXISTS search_documents")
    # pg_trgm stays: dropping an extension another object may have come to
    # depend on is not this migration's call.
