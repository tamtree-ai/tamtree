# Governance

Tamtree is led by its founding team, the partners of the partnership trading
as "Tamtree". This page says who decides what, and how a contribution becomes
part of the project.

## Roles

- **Users** run Tamtree and report problems and ideas in issues.
- **Contributors** send pull requests. Anyone can be one: you only need to
  accept the [Contributor License Agreement](CONTRIBUTOR_LICENSE_AGREEMENT.md),
  which the CLA check asks you to do on your first pull request.
- **Maintainers** review and merge pull requests, triage issues, and cut
  releases. They are the members of the `tamtree-ai` GitHub organisation with
  write access to this repository.
- **The Tamtree team** (the founders) owns the project's direction, its
  licenses, its trademarks and its releases, and has the final say when
  maintainers disagree.

## How decisions are made

- **Day-to-day changes** are decided in pull request review. A change needs
  one maintainer's approval and green checks before it merges.
- **Larger changes**, such as a new public API, a change to the plugin
  contracts, a database schema change, or a new dependency with a different
  license, start as an issue so the design can be discussed first. A decision
  that should outlast the discussion is recorded as an architecture decision
  record in [`docs/adr/`](docs/adr/).
- **The specification** in [`docs/architecture.md`](docs/architecture.md)
  describes how Tamtree behaves. A change in behavior updates it in the same
  pull request.
- Maintainers aim for agreement. When there is none, the Tamtree team decides
  and says why in the issue or pull request.

## Becoming a maintainer

Contributors who review well and land steady, careful work over time may be
invited to become maintainers by the Tamtree team. A maintainer who has been
inactive for a long time, or who breaks the [Code of Conduct](CODE_OF_CONDUCT.md),
may have the role removed.

## Licenses and releases

- The core is released under the [Functional Source License](LICENSE)
  (FSL-1.1-ALv2). Each release becomes available under Apache-2.0 two years
  after it is published. The folders listed in the [README](README.md#license)
  are Apache-2.0 from the start.
- Only the Tamtree team can change the license of future releases. A release
  keeps the license it was published under.
- Releases follow [RELEASING.md](RELEASING.md).

## Conduct and security

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
Maintainers enforce it. Security problems are reported privately, as
[SECURITY.md](SECURITY.md) describes.

## Changing this document

Changes to this document are made by pull request and need the Tamtree team's
approval.
