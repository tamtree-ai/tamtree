"""user-profile batch 1: the personal profile on `users`, and pending email changes.

`users` carried only `email`, `display_name` and the password. This adds what
the account page edits. Identity facts get typed columns; look-and-feel choices
(theme, clock format, start page, the notifications switch) live in
`preferences`, validated by `profile.Preferences`, so a later per-user UI choice
needs no migration.

`users` is account-wide (no workspace RLS), so a profile is the same in every
workspace the account belongs to. `email_change_requests` is account-wide for
the same reason; only the token's hash is stored.
"""

from alembic import op

revision = "1794800000"
down_revision = "1794700000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users
          ADD COLUMN timezone text,
          ADD COLUMN job_title text,
          ADD COLUMN phone text,
          ADD COLUMN avatar_key text,
          ADD COLUMN avatar_preset text,
          ADD COLUMN preferences jsonb NOT NULL DEFAULT '{}'::jsonb
        """
    )
    op.execute(
        """
        CREATE TABLE email_change_requests (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          new_email citext NOT NULL,
          token_hash bytea NOT NULL UNIQUE,
          expires_at timestamptz NOT NULL,
          consumed_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX email_change_requests_user_id_idx ON email_change_requests (user_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON email_change_requests TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS email_change_requests")
    op.execute(
        """
        ALTER TABLE users
          DROP COLUMN timezone,
          DROP COLUMN job_title,
          DROP COLUMN phone,
          DROP COLUMN avatar_key,
          DROP COLUMN avatar_preset,
          DROP COLUMN preferences
        """
    )
