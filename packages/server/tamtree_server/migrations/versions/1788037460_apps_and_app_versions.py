"""D16 batch 6 — `apps` and `app_versions`: the deployable unit and its
immutable history.

The Code node is a formula cell — a snippet living inside a workflow, with no
version and no deploy moment. An **App** is the other thing: code that lives
*outside* any workflow, is published deliberately, and is referenced by App
nodes as `app@version#entrypoint` (D-RT8). These two tables are that resource.

**Why versions are rows and not a column.** `apps` holds identity — what this
App is called, what language it is, where its source comes from. `app_versions`
holds everything a running workflow actually depends on: the files' content
hash, the validated manifest, the resolved package set, and eventually the image
digest Pipeline B built. A publish only ever **inserts**. Nothing rewrites a
version, because an App node pinned to `app@3` must mean the same bytes in a
year as it did the day someone pinned it — "a push to main never silently
changes a running workflow" is the entire promise of the App node, and a
mutable version row is the one way to break it while every test still passes.

**There is deliberately no `current_version` pointer.** A floating "latest"
column would be dispatched against the moment it existed, and the first
incident would be a workflow that changed behaviour because someone merged to
main. The editor's "latest published" is a `max(version)` query — cheap, and
unable to become a dispatch target by accident. `app@latest` is a thing the
publish tooling may resolve *at author time*, writing the concrete integer into
the node; it is never a thing the engine resolves at run time.

**Immutability is a GRANT, not a convention** — the mechanism `workspace_runtimes`
established for observed vs. desired state, used here for authored vs. built
state. `tamtree_app` (the publish API) may INSERT a version and DELETE one
(REM-7 deletion, registry GC), but holds **no UPDATE at all**: there is no
column of an authored version it has any business changing after the insert.
`tamtree_engine` holds a **column-scoped** UPDATE over the build columns only —
`status`, `image_digest`, `sbom_uri`, and friends — because Pipeline B runs as a
workflow in the engine worker and writes down what it built. Neither role can
rewrite the manifest, the content hash or the entrypoints. A future task that
needs to "just fix" a published version will hit a permission denied, which is
the correct outcome: the answer is always a new version.

**`content_hash` is half of Pipeline B's cache key** — `(workspace_id,
content_hash)` — which is why it is stored rather than recomputed. The other
half of the reuse story is `package_set_id`, pointing at the `code_package_sets`
row the Code node's save-time resolution pipeline already produces: an App and
a Code node declaring the same dependencies resolve once, and the plan's
"reuses `code_package_sets`" is a foreign key rather than a copied algorithm.

No secret material lands in either table and none may. An App's *code* is
tenant content and lives in the object store behind `content_hash`; what is
here is the metadata a control plane needs to decide what to build and what a
node is allowed to pin. Scoped secrets stay where §17.6 puts them.

§10.1 ownership: **server** owns both migrations. `tamtree_app` reads and writes
identity (`apps`) and inserts/deletes versions; `tamtree_engine` reads both and
updates only the build columns; `tamtree_ai` reads, because the crew `run_app`
tool (batch 8) resolves an App the same way a node does.
"""

from alembic import op

revision = "1788037460"
down_revision = "1787951060"
branch_labels = None
depends_on = None

#: Pipeline B's half of a version row — what the builder writes down after the
#: publish API has inserted what the author declared. Kept as a tuple because
#: the GRANT below and the docstring above must not be able to drift apart, and
#: because every column *not* in this list is immutable by construction.
_BUILD_COLUMNS = (
    "status",
    "status_reason",
    "image_digest",
    "sbom_uri",
    "scan_status",
    "built_at",
    "updated_at",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE apps (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          -- Human-legible and stable within a workspace. It is what a `tamtree`
          -- CLI names and what an editor shows; it is **not** what an App node
          -- stores, because a slug can be renamed and a pinned reference must
          -- not break when it is. Nodes hold `app_id`.
          slug text NOT NULL,
          CONSTRAINT apps_slug_format_check CHECK (slug ~ '^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$'),
          name text NOT NULL,
          description text,
          -- Fixed at creation. Changing an App's language is a different App:
          -- every published version, its resolved packages and its built image
          -- are downstream of this, and none of them can be reinterpreted.
          language text NOT NULL CHECK (language IN ('python', 'javascript')),
          -- Where new versions come from. 'editor' and 'upload' are pushes into
          -- Tamtree; 'git' means the repo is upstream and a webhook publishes
          -- (the git-sync kind). 'cli' is `tamtree publish` from a developer's
          -- machine or their own CI via the publish action — all three publish
          -- routes land on one API, so they are one source kind here.
          source_kind text NOT NULL DEFAULT 'editor'
            CHECK (source_kind IN ('editor', 'upload', 'cli', 'git')),
          -- Populated only for source_kind='git'. Held here rather than on the
          -- version because it describes the *binding*; which commit a given
          -- version came from is recorded on the version itself.
          git_repo_url text,
          git_ref text,
          git_path text,
          CONSTRAINT apps_git_binding_check CHECK (
            (source_kind <> 'git' AND git_repo_url IS NULL)
            OR (source_kind = 'git' AND git_repo_url IS NOT NULL AND git_ref IS NOT NULL)
          ),
          created_by uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # The identity lookup: `tamtree publish --app pricing-engine` and the
    # editor's list both go through it, and it is what makes a slug a name
    # rather than a suggestion.
    op.execute("CREATE UNIQUE INDEX apps_workspace_slug_idx ON apps (workspace_id, slug)")

    op.execute(
        """
        CREATE TABLE app_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          app_id uuid NOT NULL REFERENCES apps(id) ON DELETE CASCADE,
          -- Denormalised so RLS can be the same one-line policy every other
          -- tenant table uses. It is redundant with apps.workspace_id and that
          -- is the point: a policy that has to join is a policy that gets an
          -- exception written for it later.
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          -- Monotonic per App, starting at 1. An integer rather than a semver
          -- string because the only question a pin has to answer is "the same
          -- bytes as before, yes or no", and every scheme richer than that
          -- invites a human to publish 1.2.0 twice.
          version integer NOT NULL CHECK (version > 0),
          -- The publisher's own name for it, when they have one: a git tag, a
          -- release name. Display only — nothing resolves through it.
          label text,
          -- SHA-256 over the App's files. Half of Pipeline B's cache key
          -- (workspace_id, content_hash); the identity of the bytes a node
          -- pinned; and what makes republishing an unchanged tree a no-op
          -- rather than a rebuild.
          content_hash text NOT NULL,
          -- The validated `tamtree.yaml`, as accepted. Stored verbatim so a
          -- version can be explained a year later without re-deriving it from
          -- a manifest parser that has since moved on.
          manifest jsonb NOT NULL,
          -- Lifted out of the manifest at publish so the API can check an App
          -- node's `#entrypoint` against a column instead of parsing jsonb on
          -- the authoring path. A version with no entrypoint is not publishable.
          entrypoints text[] NOT NULL CHECK (cardinality(entrypoints) > 0),
          -- The resolved lockfile, reusing the Code node's save-time pipeline
          -- (`code_package_sets`). RESTRICT, not CASCADE: a set that a
          -- published version depends on is not garbage, and finding that out
          -- by having versions vanish would be an expensive lesson.
          package_set_id uuid REFERENCES code_package_sets(id) ON DELETE RESTRICT,
          -- Where these bytes came from — a git sha for the git-sync kind, an
          -- upload id, or null for the inline editor.
          source_ref text,
          -- Pipeline B's state machine. Every reader fails closed: only 'ready'
          -- is dispatchable, so an unrecognised value refuses rather than
          -- guesses — the same rule `workspace_runtimes.status` follows.
          status text NOT NULL DEFAULT 'pending'
            CHECK (status IN (
              'pending',   -- inserted; the build has not started
              'building',  -- BuildKit job running
              'ready',     -- image built, scanned, pushed; nodes may pin it
              'failed'     -- terminal; the publisher has to look
            )),
          -- Operator-legible why. Rendered to the publisher, so never a stack
          -- trace and never another tenant's anything.
          status_reason text,
          -- The per-workspace image Pipeline B built, by digest. The answer to
          -- "what is this workflow actually executing", and never a tag.
          image_digest text,
          sbom_uri text,
          scan_status text CHECK (scan_status IN ('pending', 'passed', 'failed')),
          published_by uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          built_at timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # What a pin resolves through, and what makes `version` monotonic rather
    # than merely intended.
    op.execute("CREATE UNIQUE INDEX app_versions_app_version_idx ON app_versions (app_id, version)")
    # Republishing an unchanged tree must find the existing version instead of
    # building it again — the >95 % cache-hit target starts here, before
    # BuildKit is ever asked.
    op.execute("CREATE INDEX app_versions_content_idx ON app_versions (workspace_id, content_hash)")
    # Pipeline B's work queue and the registry GC's scan, in one partial index:
    # the steady state of an established workspace is 'ready', and it must not
    # make this index big.
    op.execute(
        "CREATE INDEX app_versions_actionable_idx ON app_versions (status, created_at)"
        " WHERE status <> 'ready'"
    )

    for table in ("apps", "app_versions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING "
            "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
        )

    # §10.1 ownership map — explicit, never GRANT ALL.
    #
    # `apps` is ordinary identity: the admin surface owns it outright.
    op.execute("GRANT SELECT ON apps TO tamtree_app, tamtree_engine, tamtree_ai")
    op.execute("GRANT INSERT, UPDATE, DELETE ON apps TO tamtree_app")

    # `app_versions` is where the immutability promise is kept. Note what is
    # absent: `tamtree_app` gets no UPDATE of any kind. The publish API inserts
    # a version and may delete one; it cannot edit what it published, and no
    # later convenience can quietly give it that power without a migration
    # somebody has to review.
    op.execute("GRANT SELECT ON app_versions TO tamtree_app, tamtree_engine, tamtree_ai")
    op.execute("GRANT INSERT, DELETE ON app_versions TO tamtree_app")
    op.execute(f"GRANT UPDATE ({', '.join(_BUILD_COLUMNS)}) ON app_versions TO tamtree_engine")


def downgrade() -> None:
    # Versions first: they reference apps.
    op.execute("DROP TABLE IF EXISTS app_versions")
    op.execute("DROP TABLE IF EXISTS apps")
