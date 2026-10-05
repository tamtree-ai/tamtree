# Releasing

Cut a Tamtree version: publish the image and the Helm chart, create the GitHub Release, and, on their own schedule, publish the two public Python packages.

!!! info "Before you start"
    For whoever is cutting a release. You need push access to tags, CI green on the commit you will tag, and `make gates` passing on it locally. About 10 minutes to read; a release takes about as long.

[`RELEASING.md`](https://github.com/tamtree/tamtree/blob/main/RELEASING.md) at the repo root is the canonical copy of this procedure.

## What a tag does

Pushing a tag such as `v0.2.0` starts `.github/workflows/release.yml`. It runs four steps:

1. **Checks the version.** `scripts/check_release_version.py --tag vX.Y.Z` checks that the tag, the root `pyproject.toml`, the chart's `version` and `appVersion` (`deploy/helm/tamtree/Chart.yaml`) and the top entry of `CHANGELOG.md` all name the same version. The check ignores a `.devN` or `.rcN` suffix on the `pyproject.toml` version, so it will not catch a forgotten `.dev0`. If anything disagrees, the release stops before anything is published.
2. **Builds and pushes the image** from `deploy/docker/Dockerfile`, as `ghcr.io/<owner>/<repo>:X.Y.Z` and `:latest`.
3. **Packages and pushes the Helm chart** to `oci://ghcr.io/<owner>/<repo>/charts`.
4. **Creates the GitHub Release**, using the `## [X.Y.Z]` section of `CHANGELOG.md` as the notes, with the chart's `.tgz` attached.

No extra secret is needed: publishing to GHCR and creating the release both use the built-in `GITHUB_TOKEN`, with `packages: write` and `contents: write`. Only a registry other than GHCR would need a new secret.

Running `release.yml` by hand (`workflow_dispatch`) is always a dry run. It builds the image and packages the chart but pushes nothing and creates no release, so it is safe to run at any time.

## Cut a release

1. Set `[project].version` in the root `pyproject.toml` to the final `X.Y.Z` (remove any `.devN`), and set the chart's `version` and `appVersion` to the same.
2. In `CHANGELOG.md`, move the `[Unreleased]` entries into a new `## [X.Y.Z] - <date>` section, and update the comparison links at the bottom.
3. Run `python scripts/check_release_version.py`. Without `--tag` it checks the files only; it should print "release version OK".
4. Run `make gates`. If you can, also do a dry run: in GitHub, open Actions, choose **release**, then **Run workflow**.
5. Commit the version change and push it to `main`.
6. Wait for CI to pass on that commit. `release.yml` does not check this for you.
7. Tag that commit and push the tag. Pushing the tag starts the release:

    ```sh
    git tag vX.Y.Z
    git push origin vX.Y.Z
    ```

## What CI has already checked

`release.yml` adds only the version check and the publishing. Everything else runs in `ci.yml` on every push: it builds the image and runs `compose-smoke`, `prod-compose-smoke`, `restore-smoke`, `helm-smoke` and the Trivy scan ([Gates and boundaries](gates.md)). That is why step 6 matters: if CI did not pass on the tagged commit, the release publishes an image those checks never saw.

## Publishing the public Python packages

Two packages from this repo are published to PyPI, separately from the product release and on their own schedule:

- **`tamtree-plugin-sdk`**, the plugin contract. Its version is `CONTRACTS_VERSION`, read from `packages/plugin-sdk/tamtree_plugin_sdk/_version.py`, so it needs no separate bump: publish when the contract has changed since the last upload.
- **`tamtree-exec`**, the code sandbox and `run_code`. The App Runtime agent, in another repo, installs it. Its version is set in `packages/exec/pyproject.toml`, and any change to its code needs a new version number.

The kernel, `tamtree-kernel`, is never published: it carries the classifier `Private :: Do Not Upload`, so PyPI rejects any upload of it.

```sh
make wheels               # builds only the two public packages, into dist/public
make public-wheels-check  # installs only those into a fresh environment and checks they stand alone
make publish-check        # the gate before uploading
UV_PUBLISH_TOKEN=pypi-… make publish-wheels
```

!!! warning
    An upload to PyPI cannot be undone. Rehearse on TestPyPI first, with its own account and token (a PyPI token is rejected there):

    ```sh
    UV_PUBLISH_TOKEN=pypi-… make publish-wheels PUBLISH_URL=https://test.pypi.org/legacy/
    ```

`PUBLISH_URL` is the only setting, and `make publish-check` checks whichever index it names. One package can be released while the other keeps its version. If a version is already on the index, `publish-check` lets it through only when every file built for it matches the uploaded file byte for byte, and `uv publish` does not upload those files again. A changed file under a published version is refused: increase the version.

Neither `make gates` nor CI uploads anything.

## Next

- [Gates and boundaries](gates.md): everything CI checks before you tag.
- [Versioning](../../developer-guide/package/versioning.md): how `CONTRACTS_VERSION` changes and what plugins pin.
