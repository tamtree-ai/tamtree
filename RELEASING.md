# Releasing Tamtree

Releases are cut by **pushing a `vX.Y.Z` tag**. That tag triggers
`.github/workflows/release.yml`, which publishes the production image and the
Helm chart to GHCR and creates a GitHub Release from `CHANGELOG.md`.

## What the automation does (on a `vX.Y.Z` tag)

1. **Version gate** — `scripts/check_release_version.py --tag vX.Y.Z` asserts the
   tag, `pyproject.toml`, the Helm chart `version`/`appVersion`, and the top
   `CHANGELOG.md` entry all agree. A mismatch fails the release before anything
   is published.
2. **Image** — builds `deploy/docker/Dockerfile` and pushes
   `ghcr.io/<owner>/<repo>:X.Y.Z` and `:latest`.
3. **Helm chart** — `helm package` then `helm push` to
   `oci://ghcr.io/<owner>/<repo>/charts`.
4. **Compose bundle** — `scripts/release_bundle.py` packs `deploy/docker` and
   `deploy/monitoring` as `tamtree-docker.tar.gz`, with the Compose files pinned
   to `ghcr.io/<owner>/<repo>:X.Y.Z` and no build block, then checks that it
   resolves without the source tree. The docs' install page downloads it from
   `releases/latest/download/tamtree-docker.tar.gz`, so keep the name.
5. **GitHub Release** — extracts the `## [X.Y.Z]` section of `CHANGELOG.md` as
   the release notes and attaches the packaged chart `.tgz` and the bundle.

**First release only:** GHCR creates the image and chart packages as private.
Make both public once (org → Packages → `tamtree` and `tamtree/charts/tamtree`
→ Package settings → Change visibility), or nobody else can pull them.

## Credentials

- **GHCR (image + chart): none needed beyond the built-in `GITHUB_TOKEN`.** The
  workflow requests `packages: write` and logs in as `github.actor`. No external
  registry secret is required.
- **GitHub Release:** the same `GITHUB_TOKEN` (`contents: write`).
- If you later publish to a **non-GHCR** registry (Docker Hub, ECR, GAR), add
  the registry login secret and change the `REGISTRY`/login steps — that is the
  only part that needs credentials this repo does not already have.

## Cutting a release (manual steps → the tag does the rest)

1. Bump `pyproject.toml` `[project].version` to the final `X.Y.Z` (drop any
   `.devN`), and set the Helm chart `version` **and** `appVersion` to `X.Y.Z`.
2. In `CHANGELOG.md`, move the **[Unreleased]** items into a
   `## [X.Y.Z] - <date>` section and refresh the compare/link footer.
3. Run the gate locally: `python scripts/check_release_version.py` (expect
   "release version OK").
4. Run the full gates (`make gates`) and, ideally, a dry run of the release
   workflow (Actions → **release** → *Run workflow*) — it builds the image and
   packages the chart **without pushing or releasing**.
5. Commit, then tag and push:
   ```sh
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```
   Pushing the tag is the release action — the workflow publishes from there.
6. Add the release to the **release log** below, with the date it became
   publicly available. Commit that on `main` the same day.

## Release log (license conversion dates)

The core is FSL-1.1-ALv2 (see the README's License section). Each release carries a
grant of Apache-2.0 that takes effect **on the second anniversary of the date
we make that release available**, so every release converts on its own date.
This log is the record of those dates; keep it accurate and never rewrite a
past row.

- **Published** is the first day the release was publicly available: the
  public repository tag, the public image or chart on GHCR, or a public wheel,
  whichever came first. A tag in a private repository or a private package is
  not publication.
- **Apache-2.0 from** is the same calendar date two years later.
- The Apache-2.0 perimeter (`packages/plugin-sdk/`, `packages/widget/`,
  `clients/`, `examples/`, `plugins/`, `schemas/`) is Apache-2.0 from the start
  and needs no row.

| Version | Published | Apache-2.0 from | Notes |
|---|---|---|---|
| 0.1.0 | 2026-12-10 | 2028-12-10 | First public release (tag, GHCR image and chart). The source repository went public on 2026-12-09, before any release. |
| 0.2.0 | 2026-12-12 | 2028-12-12 | Tag, GHCR image and chart, and GitHub Release, all on 2026-12-12. |

## Notes

- `ci.yml` runs the fast gates on every pull request and push to `main`. Its
  image build and the Compose/Helm/Trivy smokes run on demand (Actions → **ci**
  → *Run workflow*): run them before tagging. `release.yml` is only the
  publish-and-tag path.
- `workflow_dispatch` is a **dry run**: it builds and packages but pushes
  nothing and creates no release — safe to run any time to validate the build.
- `release.yml` ignores tags with a `-` suffix (`!v*.*.*-*`), so a tag such as
  `v0.2.0-rc.1` publishes nothing.

## Publishing the public wheels

Separate from the product release above, and on its own cadence. Exactly two
packages from this repo are ever published, and the kernel,
`tamtree-kernel`, is never one of them. It carries `Private :: Do Not Upload`,
which PyPI refuses outright.

- **`tamtree-plugin-sdk`**: the plugin contract. **Its version is
  `CONTRACTS_VERSION`**, read from `packages/plugin-sdk/tamtree_plugin_sdk/_version.py`
  by `[tool.hatch.version]`. It is the number plugins pin as `[contracts] sdk =
  "^2.x"`, so publishing needs no separate bump, only for the contract to have
  moved since the last upload.
- **`tamtree-exec`**: the sandbox and `run_code`. The App Runtime agent
  lives in another repo and **installs** it rather than reimplementing
  it; that is what makes "a Code step produces byte-identical output through
  either driver" a property of the code. Its version is the literal in
  `packages/exec/pyproject.toml`, and any change to what it executes is a new
  number: one version must never name two executors.

```sh
make wheels               # builds ONLY the two public packages, into dist/public
make public-wheels-check  # installs only those into a fresh venv and proves they stand alone
make publish-check        # the gate
UV_PUBLISH_TOKEN=pypi-… make publish-wheels
```

Rehearse on TestPyPI first, because the mistake this guards against has no undo.
`PUBLISH_URL` is the only setting, and the gate reads whichever index it names:

```sh
UV_PUBLISH_TOKEN=pypi-… make publish-wheels PUBLISH_URL=https://test.pypi.org/legacy/
```

TestPyPI needs its own account and its own token; a PyPI token is rejected there.

**One package can release while the other stays put.** If a public package's
version is already on the index, the gate lets it through only when every file
built for it is already there byte for byte (same sha256). `uv publish
--check-url`, derived from the same `PUBLISH_URL`, then skips those files. The
builds are reproducible (hatchling), so an unchanged package rebuilds to identical
bytes. A changed file under a published number is refused: bump the version.

### Why the gate exists

This is a uv workspace with eleven `tamtree-*` packages, and
`uv build --all-packages` writes all of them into one `dist/`. A single
`uv publish dist/*` would claim eleven names on PyPI at once, and **a name+version
on PyPI can never be reused — not even after a delete.** So `make wheels` builds
into a directory of its own, and `scripts/check_publish.py` reads that directory
rather than trusting the intent behind it. It also checks that the wheel is
installable by someone with no checkout (no workspace siblings, no
`[tool.uv.sources]`), that each wheel holds only its own package, that the
version is a final release, and — with
`--check-index` — that the version is not already on **the index the upload is
about to write to**. That last emphasis was paid for: the first cut of this gate
took the read index and the upload URL as separate arguments, so the TestPyPI
rehearsal was gated by asking PyPI. The gate opened and TestPyPI rejected the
upload as a duplicate. It derives one from the other now, and refuses a host it
has no read API for rather than falling back to PyPI.

`PUBLIC_PACKAGES` in the Makefile and `PUBLISHABLE` in the gate are the same
decision written twice; `packages/kernel/tests/test_publishable.py` fails if they
drift apart.
