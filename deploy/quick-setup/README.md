# Quick setup from a release tag

To try a specific release locally, without touching your dev loop or any
other install, run it from its git tag:

```sh
make setup-compose TAG=v0.1.0                     # or: deploy/quick-setup/compose.sh v0.1.0
make setup-compose TAG=v0.1.0 ARGS="--profile local-ai"
make setup-ls                                           # every quick-setup stack, URL and status
make setup-down TAG=v0.1.0                        # stop it; volumes kept
make setup-down TAG=v0.1.0 ARGS=--purge           # stop it and delete its data
```

The script checks the tag out into its own worktree, builds `tamtree:<tag>`
from it (once: the build is skipped when the image already carries the tag's
commit; `--rebuild` forces it), and runs **that tag's own**
`deploy/docker/docker-compose.yml`, not the one on your branch.

**Isolation.** Each tag is its own stack, so several tags can run at once
beside `make dev` (:8000/:8001), the `tamtree-dev` infra and an install from
`deploy/docker`:

- The tag becomes a slug: lowercased, `.` and `_` turned into `-`
  (`v0.1.0` → `v0-1-0`). The Compose project is `tt-<slug>`, so
  its containers, networks and volumes are all named after it.
- Each stack gets a block of 10 host ports, the first free one from 18000:
  +0 api and studio, +1 webhook ingress, +2 Qdrant, +3 Ollama. Qdrant and
  Ollama stay bound to `127.0.0.1`. The tag's hard-coded ports are replaced
  through a generated `ports: !override` file, and the script refuses to start
  if any service would still publish a port outside the block.
- Open the studio at `http://<slug>.localhost:<port>` (printed at the end).
  `*.localhost` resolves to your machine with no `/etc/hosts` edits, and
  because browsers scope cookies by host, signing in to one tag does not sign
  you out of another. `TAMTREE_PUBLIC_URL` is set to that address.

**State** lives in `~/.tamtree-quick-setup` (`TAMTREE_QUICK_STATE` moves it):
`worktrees/<tag>`, `compose/<slug>/env` (the generated `TAMTREE_ROOT_KEY` and
`TAMTREE_JWT_SECRET`, mode 600; add your own settings below the managed lines)
and `ports.tsv`, the port registry.

**Signing in.** On a new stack the script creates the first account through
the app's sign-up (`admin@tamtree.test`, with a generated password), keeps it
in the stack's `admin` file (mode 600) and prints it after every run, with the
`make setup-down` commands to stop and clean up. The `make dev` sign-in does
not exist here: release stacks run with `TAMTREE_ENV=prod`, where
`tamtree seed --dev` refuses to run.

**Re-running a tag upgrades its stack in place**: same secrets, same port, the
volumes kept, and `migrate` runs again. Moving a stack *back* to an older tag
is not supported. Start that tag as its own stack instead.

`down` acts only on `tt-<slug>`; nothing here prunes. The worktree and the
image are kept for the next run (`git worktree remove`, `docker image rm
tamtree:<tag>` to drop them).

The same scripts run a tag's Helm chart on docker-desktop: see
"Quick setup from a release tag" in `deploy/helm/README.md`.
