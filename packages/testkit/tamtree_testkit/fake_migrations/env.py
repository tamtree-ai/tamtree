"""The fake extension's Alembic environment: the one call an extension's
`env.py` makes."""

from tamtree_server.ext.db import run_extension_migrations

run_extension_migrations()
