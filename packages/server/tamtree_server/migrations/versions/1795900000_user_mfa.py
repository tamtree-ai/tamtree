"""The authenticator-app second factor.

`user_mfa` holds one time-based one-time-password secret per account, sealed
with the instance root key (`crypto.seal_account_secret`, bound to the user id
as associated data). A row with `enabled_at` NULL is an enrolment that was
started and not yet confirmed; only a confirmed row asks for a code at login.
`last_used_step` is the newest 30-second step a code was accepted for, so the
same code cannot be replayed.

`user_recovery_codes` holds the ten one-use codes shown once at enrolment,
hashed with Argon2id.

Both belong to an account, like `users` and `email_change_requests`, not to
any one workspace: an account signs in once for every workspace it belongs
to. So neither carries `workspace_id` or row-level security, and both are in
`NON_TENANT_TABLES` (`test_migration_0002.py`).

Additive: the previous release never reads either table.
"""

from alembic import op

revision = "1795900000"
down_revision = "1795800000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE user_mfa (
          user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
          totp_secret_enc bytea NOT NULL,
          enabled_at timestamptz,
          last_used_step bigint,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_mfa TO tamtree_app")
    op.execute(
        """
        CREATE TABLE user_recovery_codes (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          code_hash text NOT NULL,
          used_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX user_recovery_codes_user_id_idx ON user_recovery_codes (user_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_recovery_codes TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS user_recovery_codes")
    op.execute("DROP TABLE IF EXISTS user_mfa")
