# Releasing

*For: whoever is cutting a Tamtree version. · Assumes: `make gates` is green
on `main`.*

Releases are cut by **pushing a `vX.Y.Z` tag**. The tag triggers
`.github/workflows/release.yml`, which publishes the production image and the
Helm chart to GHCR and creates a GitHub Release from `CHANGELOG.md`. Nothing
about cutting a release is manual beyond the version bump and the tag push —
the automation does the rest.

## What the tag triggers

1. **Version gate** — `scripts/check_release_version.py --tag vX.Y.Z` asserts
   the tag, `pyproject.toml`, the Helm chart's `version`/`appVersion`, and the
   top `CHANGELOG.md` entry all agree. A mismatch fails the release before
   anything publishes.
2. **Image** — builds `deploy/docker/Dockerfile`, pushes
   `ghcr.io/<owner>/<repo>:X.Y.Z` and `:latest`.
3. **Helm chart** — `helm package` then `helm push` to
   `oci://ghcr.io/<owner>/<repo>/charts`.
4. **GitHub Release** — extracts the `## [X.Y.Z]` section of `CHANGELOG.md`
   as release notes, attaches the packaged chart `.tgz`.

No external registry secret is needed — GHCR publish and the GitHub Release
both use the built-in `GITHUB_TOKEN` (`packages: write` + `contents: write`).
Moving to a non-GHCR registry is the one part that would need a new secret.

## Cutting one

1. Bump `pyproject.toml`'s `[project].version` to the final `X.Y.Z` (drop any
   `.devN`), and set the Helm chart's `version` **and** `appVersion` to match.
2. In `CHANGELOG.md`, move `[Unreleased]` into a `## [X.Y.Z] - <date>`
   section and refresh the compare/link footer.
3. Run `python scripts/check_release_version.py` locally — expect "release
   version OK" before going further.
4. Run `make gates`, and, ideally, a dry run of the release workflow
   (Actions → **release** → *Run workflow*): it builds and packages without
   publishing.
5. Commit, then:
   ```sh
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```
   Pushing the tag **is** the release action.

`workflow_dispatch` on `release.yml` is always a dry run — it builds and
packages but never pushes an image, chart, or GitHub Release, so it's safe to
run any time to validate the build without side effects.

## What `ci.yml` already covers, so `release.yml` doesn't have to

The main CI workflow builds the image and runs the Compose/Helm/Trivy smokes
on **every** push — see [Gates and boundaries](gates-and-boundaries.md).
`release.yml` only adds the version gate and the publish-and-tag step; by the
time a tag is pushed, the image has already passed `compose-smoke`,
`prod-compose-smoke`, `helm-smoke`, and the Trivy CVE scan on the commit
being tagged.

## See also

- [`RELEASING.md`](https://github.com/tamtree/tamtree/blob/main/RELEASING.md)
  — the canonical version of this page, at the repo root.
- [Gates and boundaries](gates-and-boundaries.md) — everything that already
  ran before you tag.
