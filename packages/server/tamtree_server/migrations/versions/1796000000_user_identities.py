"""Linked identities: sign-in through identity providers.

`user_identities` maps a provider's stable id for a person, `(issuer,
subject)`, to one Tamtree account. Unique on `(issuer, subject)`, so a provider
account signs in as one account only. `email_at_link` is the address the
provider asserted when the link was made, kept for display and audit; sign-in
never matches on it again.

Account-wide like `users`, `email_change_requests` and `user_mfa`: an account
signs in once for every workspace it belongs to. So no `workspace_id` or
row-level security; listed in `NON_TENANT_TABLES` (`test_migration_0002.py`).

Additive: the previous release never reads it.
"""

from alembic import op

revision = "1796000000"
down_revision = "1795900000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE user_identities (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          provider text NOT NULL,
          issuer text NOT NULL,
          subject text NOT NULL,
          email_at_link citext,
          linked_at timestamptz NOT NULL DEFAULT now(),
          last_login_at timestamptz,
          UNIQUE (issuer, subject)
        )
        """
    )
    op.execute("CREATE INDEX user_identities_user_id_idx ON user_identities (user_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_identities TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS user_identities")
