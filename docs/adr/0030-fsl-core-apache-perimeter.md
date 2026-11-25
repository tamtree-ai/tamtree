# ADR 0030 — The core is licensed FSL-1.1-ALv2; a perimeter is Apache-2.0

**Status** Accepted · **Decided** 2026-11-13, confirmed 2026-11-25 · **Accepted** when `feat/licensing` merges
to `main` (merge commit recorded then)

*Planned in the `2026-11-10-licensing` planning subproject. It replaces the license half of architecture decision
D4; the other half (the core is complete and self-hostable on its own) stands.*

---

## Context

D4 licensed the whole core Apache-2.0. Apache-2.0 lets anyone take the complete product, rename it, and sell it or
host it as a competing service. Every source-available vendor in this market that started permissive later
tightened its license after someone did exactly that, and each change cost community trust. Changing course
before the first public release costs license files and documentation, not code.

The planning subproject compared Apache-2.0, AGPL, Elastic License 2.0, the n8n Sustainable Use License, PolyForm
Shield, BSL and FSL against four goals: anyone may self-host for free, nobody may resell it or host it as a
competitor, users are never stranded, and the license needs no later change. Only FSL met all four.

Two narrower questions were then answered (2026-11-25):

- **Is a two-year window enough?** Under FSL each release becomes Apache-2.0 two years after publication, and from
  then on anyone may fork that release, rename it and sell it. Accepted: they get the core as it was two years
  earlier, without the name and without an upgrade path. The alternative that never opens (PolyForm Shield)
  strands users if the project stops and makes adoption and customers' legal reviews harder.
- **What may not be built on it?** Only products that compete with Tamtree. A company may build the engine into an
  unrelated product it sells. A license limited to internal business use (the n8n model) would also have
  blocked agency and consulting work.

## Decision

1. **The core is licensed FSL-1.1-ALv2.** Anyone may install, modify and use it, including commercially. Nobody
   may offer it, or a fork, as a competing product or service. Each release becomes Apache-2.0 two years after it
   is published.
2. **A perimeter is Apache-2.0 from the start:** `packages/plugin-sdk`, `packages/widget`, `clients/python`,
   `clients/typescript`, `examples/`, `plugins/`, `schemas/`. Plugin authors, integrators and sites embedding the
   widget have no license questions. Each perimeter folder carries its own `LICENSE` and `NOTICE`.
3. **`packages/exec` (`tamtree-exec`) is core, under FSL,** although it is published as a public wheel. It is the
   sandbox and code runner, and it ships with the product.
4. **The name and logo are protected by trademark,** independent of any code license.
5. **The core is never called open source.** It is *fair source*, *source-available* or *free to self-host*. The
   perimeter may be called open source.
6. **Contributions come in under a license-style contributor agreement** (an Apache-style CLA, not an
   assignment), so a contribution can ship under FSL and under the later Apache-2.0 grant.

## Consequences

- **A competitor can always have Tamtree as it was two years ago,** without the name. That is the accepted
  trade-off.
- **The license files, package metadata and license audit change together.** The root, `packages/kernel` and
  `packages/exec` `LICENSE` files are FSL-1.1-ALv2; every manifest declares the license of its folder; the license
  audit fails CI on any manifest or `LICENSE` file that does not match its folder, and no longer judges our own
  FSL packages by the third-party dependency allowlist (§18.3), which still forbids FSL in a dependency.
- **Each release's conversion date is recorded** in the release log in `RELEASING.md`, from the day it is first
  publicly available.
- **The existing git history is not published.** Every commit before this decision carries an Apache-2.0
  `LICENSE`; the public repository starts from a clean snapshot.
- **The core's license says nothing about code that ships apart from it.** An application extension (§8) carries
  its own license.
- **Legal work precedes publication:** one legal owner of the copyright, review of the license texts and the
  contributor agreement, and the trademark filing. It blocks the public release, not engineering.
