# Compatibility promises

What you can rely on when you build on Tamtree or run it yourself, and what can change between releases.

Tamtree is before its 1.0 release. The promises below apply to every `0.x` release. They will get stronger at 1.0, never weaker.

## Versions

Tamtree releases are numbered `0.MINOR.PATCH`.

- A **patch** release (`0.4.1` → `0.4.2`) only fixes bugs and security problems. It never needs a configuration change, and it never removes anything.
- A **minor** release (`0.4` → `0.5`) can add features and can run database migrations. It can remove something only after a deprecation, as described below.

Every release is listed in [`CHANGELOG.md`](../CHANGELOG.md), with anything deprecated or removed called out.

## The `/v1` API

The `/v1` REST API changes only by addition while Tamtree is `0.x`:

- New endpoints, new optional request fields and new response fields can appear in any minor release. Clients should ignore response fields they do not recognise.
- An existing endpoint, field or accepted value is not removed or changed incompatibly without **one minor release of deprecation** first. A deprecated operation is marked `deprecated` in the OpenAPI schema (`/v1/openapi.json`) and listed in the changelog. It is removed no earlier than the next minor release.
- Every change to the `/v1` schema is checked against a committed snapshot before it can merge, so none of them slip in by accident.

The `/api` endpoints that the Tamtree web app uses are internal. They can change in any release, so do not build on them.

## Plugin contracts

Plugins build against the SDK contracts in `tamtree-plugin-sdk`, versioned by `CONTRACTS_VERSION` using semver:

- Contracts only grow within a major version: new optional fields and methods, always with defaults.
- An incompatible change ships alongside the old contract for at least one minor release, with a `DeprecationWarning` on the old path. The old contract is removed only at the next major version.
- A plugin declares the contracts version it was built against, and Tamtree refuses to load a plugin it cannot satisfy instead of failing later.

The plugin developer guide's "Versioning and compatibility" page has the details.

## Upgrading

Upgrading from the **previous minor release** is supported. From any `0.N.x` you can go straight to the latest `0.N+1.x`.

To skip minors, upgrade through each one in turn: `0.3` → `0.4` → `0.5`, not `0.3` → `0.5`.

Each upgrade is:

1. Back up the database.
2. Deploy the new image.
3. Run `tamtree db upgrade` before starting the API and workers. The Compose and Helm deployments run it for you as a one-off job.

Workers refuse to start against a database schema they were not built for, so a skipped migration fails loudly instead of corrupting runs.

Downgrading is not supported. To go back, restore the backup you made in step 1.

## Release cadence

There is no fixed schedule before 1.0. Minor releases ship when they are ready. Patch releases ship as needed, and security fixes ship as soon as they are ready.

## Support window

Bug and security fixes go into the **latest release** only. Earlier releases do not get fixes, so stay on the latest minor. [`SECURITY.md`](../SECURITY.md) explains how to report a vulnerability.
