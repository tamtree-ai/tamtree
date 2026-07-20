"""H1 / §10.3 §19.4: the `threads` schema is a distinct trust zone. Create the
dedicated role `tamtree_threads` (NOSUPERUSER NOBYPASSRLS NOLOGIN, like the other
runtime roles), own the `threads` schema by it, and revoke it from PUBLIC so only
the ai-worker's thread-store connection can reach conversation state.

The LangGraph checkpointer tables (`checkpoints`, `checkpoint_writes`,
`checkpoint_blobs`, `checkpoint_migrations`) are created at runtime by
`AsyncPostgresSaver.setup()` under `search_path=threads`; because the schema is
owned by `tamtree_threads` and the ai-worker connects as that role, the tables
land owned by it. An upgrade of an existing deployment (where the worker created
the schema ad-hoc as the superuser) is handled by reassigning the schema and any
existing objects to `tamtree_threads`.

No grant to `tamtree_app` / `tamtree_engine` / `tamtree_ai`: reaching the thread
store from any component other than the ai-worker thread pool is exactly what
this closes.
"""

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'tamtree_threads') THEN
            CREATE ROLE tamtree_threads
              NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOLOGIN;
          END IF;
        END
        $$;
        """
    )
    # Fresh install: create the schema owned by tamtree_threads. Upgrade: the
    # schema already exists (owner = the superuser that ran the worker) — reassign
    # it and every object in it to tamtree_threads so the dedicated role owns them.
    op.execute(
        """
        DO $$
        DECLARE obj record;
        BEGIN
          IF EXISTS (SELECT FROM information_schema.schemata WHERE schema_name = 'threads') THEN
            EXECUTE 'ALTER SCHEMA threads OWNER TO tamtree_threads';
            FOR obj IN SELECT tablename FROM pg_tables WHERE schemaname = 'threads' LOOP
              EXECUTE format('ALTER TABLE threads.%I OWNER TO tamtree_threads', obj.tablename);
            END LOOP;
            FOR obj IN SELECT indexname FROM pg_indexes WHERE schemaname = 'threads' LOOP
              EXECUTE format('ALTER INDEX threads.%I OWNER TO tamtree_threads', obj.indexname);
            END LOOP;
          ELSE
            EXECUTE 'CREATE SCHEMA threads AUTHORIZATION tamtree_threads';
          END IF;
        END
        $$;
        """
    )
    # Only tamtree_threads (and the owner, implicitly) may touch the schema.
    op.execute("REVOKE ALL ON SCHEMA threads FROM PUBLIC")
    op.execute("GRANT USAGE, CREATE ON SCHEMA threads TO tamtree_threads")


def downgrade() -> None:
    # Leave the threads schema + its data in place (dropping it would destroy live
    # conversation state); just relinquish the dedicated role's ownership and drop
    # it. Reassign owned objects back to the current owner so DROP ROLE succeeds.
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'tamtree_threads') THEN
            EXECUTE 'REASSIGN OWNED BY tamtree_threads TO ' || quote_ident(current_user);
            EXECUTE 'DROP OWNED BY tamtree_threads';
            DROP ROLE tamtree_threads;
          END IF;
        END
        $$;
        """
    )
