# Versioning and compatibility

*For: anyone shipping an extension someone else will keep running. · Assumes:
you have something that works and now have to promise it keeps working.*

Three different things carry a version, and they are governed by three different
rules:

| What | Version of | Rule | Enforced |
|---|---|---|---|
| `[contracts] sdk` | the **SDK contracts** your code compiles against | caret range, pin low | refused at boot |
| `[plugin] version` | your **distribution** | ordinary semver, yours to choose | not enforced — it is metadata |
| `spec.version` | a **declarative extension's** content | must increase on every content change | refused at import (422) |

## `CONTRACTS_VERSION` — the number that matters

The plugin SDK publishes one version for the whole contract surface —
`tamtree_plugin_sdk.CONTRACTS_VERSION`, currently **2.0.0**, which is also the
`tamtree-plugin-sdk` distribution's version. Your manifest states the range you
were built against:

```toml
[contracts]
sdk = "^2.0"
```

At boot, the registry compares the instance's `CONTRACTS_VERSION` against your
requirement, and **refuses the plugin if it does not satisfy it** — naming both
numbers. Nothing loads, so nothing half-works.

Check what a given kit provides:

```sh
uv run python -c "import tamtree_plugin_sdk as k; print(k.CONTRACTS_VERSION)"
```

### How the range is read

Two requirement forms are supported, and caret is the one you want:

| Requirement | Satisfied by | Notes |
|---|---|---|
| `^2.0` | any `2.x` at or above `2.0` | **the right answer for almost everyone** |
| `^2.4` | any `2.x` at or above `2.4` | locks you out of 2.0–2.3 for no benefit |
| `^0.3` | `0.3.x` only | below 1.0, caret pins major *and* minor |
| `2.0.0` | exactly that | a prefix match: `2.0` also matches `2.0.7` |

!!! tip "Pin the contract version LOW"

    `^2.0` means "any 2.x, 2.0 or above". A server running contracts 2.4 accepts
    it, and so will 2.9 and every future 2.x — **you upgrade Tamtree without
    touching your plugin**. Pin `^2.4` and you have excluded every 2.3 server in
    exchange for nothing, because 2.4 does not remove anything 2.0 had.

    Raise the floor only when you actually call something newer: a member added
    in 2.3 makes `^2.3` honest. A guardrail that uses only what 2.0 had stays
    `^2.0`.

### What "additive only" has meant in practice

Every release from 1.0.0 to 1.45.0 was additive, and the record is in
`packages/plugin-sdk/tamtree_plugin_sdk/_version.py` — one annotated entry per
bump, each stating why a `^1.x` pin still loaded.

**2.0.0 is the one break so far**: the SDK separation (D17), when the contract
moved into its own published package. Its entry lists every incompatible change,
and [Migrating to contracts 2.0](migrating-to-2.0.md) is the checklist. That is not a promise made in prose; it is
the file a reviewer reads before agreeing to a version number.

You are protected in three ways:

- **Version mismatches are caught at startup, not mid-run.** A plugin built
  against contracts your server does not provide is refused with a clear message.
  A run never fails halfway through because of version skew.
- **Interfaces only grow within a major version.** New optional fields, new
  methods with defaults, new enum members. Nothing is renamed or removed.
- **Breaking changes get a grace period.** A replaced interface ships alongside
  the old one for at least one minor release, with a deprecation warning, and
  both are accepted during that window. You get a full release cycle to migrate.

**One caveat worth knowing**, because it is the exception that has actually
bitten: several bumps added members to `ExecutionContext` — `run_tool` (1.13.0),
`variables`/`set_variable` (1.14.0), `knowledge_search`/`check` (1.15.0). That is
an object the platform hands *to* your node, so you call it rather than implement
it, and nothing changes for you. Unless you hand-rolled your own context double
in tests instead of using `FakeExecutionContext` — in which case it now needs
those methods to satisfy `isinstance`. Use the kit's double and this never
applies.

### Leave `tamtree-plugin-sdk` unpinned in `dependencies`

```toml
[project]
dependencies = ["tamtree-plugin-sdk"]     # no version constraint
```

Tamtree releases publish a **Docker image and a Helm chart**, not Python wheels,
so the kit is not on PyPI yet and a constraint like `>=1.0` fails to resolve.
Unpinned, it is satisfied by whatever is already installed. The version discipline
lives in `[contracts] sdk`, which is checked at boot — not in the dependency
line, which is not.

## Your own distribution version

`[plugin] version` is yours, is ordinary semver, and is **not enforced by
anything**. What reads it:

- the **boot inventory**, which records name, version and manifest hash for every
  plugin loaded at every boot;
- the **plugin set** and `tamtree plugin rollout`, which compare a declared set of
  pinned requirement lines against what each process actually loaded — that
  comparison speaks in *distribution* names and versions, not manifest names, so
  keep the two coherent;
- the marketplace listing, when there is one.

Version it for your users' sake, not for the platform's. In particular, say in
your README which Tamtree contract range you support, because a consumer whose
operator runs an older instance has no other way to find out before the refusal.

## Declarative extensions: the version bump rule

A published spec's `version` must **increase on every content change**. Change
the URL, the pagination mode, the record mapping — anything — and raise it; the
server refuses (422) a changed spec whose version stayed put, whether it arrives
over the API, over git sync, or in a re-imported package. The message names the
installed version and the one to bump to.

The reason is that every flow already using the extension resolves it **by
name**. An unversioned edit would change their behaviour silently, with nothing
in any record to point at afterwards.

Three properties worth knowing:

- **It does not auto-bump.** A server that quietly renumbers your file
  legitimizes the exact silent mutation the rule exists to surface.
- **Formatting is not change.** Comparison is over the *validated* spec, so
  reordering keys or writing out a default costs you nothing.
- **Going down is never allowed**, even with identical content, because consumers
  record the version they ran against and a version that moves both ways makes
  that record useless. A republish with identical content at a *higher* version
  is fine.

Recording is all it is today: a flow or an ingest run notes the version it
resolved, but nothing **pins** to one. Per-use pinning is a marketplace-track
question, and recording is what keeps it answerable.

`ExtensionManifest.version` and `KnowledgeSourceSpec.version` both default to 1,
so every manifest and spec written before versions existed still validates.

## How each artifact upgrades

The two halves of a package upgrade differently, and the difference should shape
which tier you pick before it shapes what you promise anyone.

**A declarative extension upgrades by re-import.** Bump `version`, re-import the
package. No restart, and it works on Cloud.

**A code plugin upgrades with the image.** Discovery is boot-time entry points,
so a new version reaches a running instance only by rebuilding the image (or the
venv) and restarting the workers. There is no hot reload and no auto-update
channel — SEC-G1 is why: a plugin that could install itself at runtime would undo
the property that plugins come only from what an operator put in the image.

In practice:

- **Self-host:** rebuild, redeploy, restart — three tracked steps, not a manual
  ceremony. An operator declares the new version in the **plugin set**, runs
  `make plugins-recycle` (or a `helm upgrade` carrying the new set hash), and
  reads `tamtree plugin rollout` to confirm every component came back running it.
  Still plan it as a deployment — but one that drops no runs: *the process
  restarts; your service doesn't.* An in-flight run keeps using the code it
  started with; the next run picks up the new version. Full flow:
  [Publishing](publishing.md#rolling-a-new-version-out) and
  [Updating plugins without downtime](../../self-hosting/index.md#updating-plugins-without-downtime).
- **Cloud:** you do not upgrade a plugin, because in-process plugins are not a
  Cloud mechanism at all ([Cloud extensibility](what-runs-where.md)).
  Verified plugins (R7) move with the shared image on Tamtree's cadence, not
  yours.

**Neither half has an auto-update channel.** Nothing watches a registry for new
versions and applies them. Consumers re-import, or their operator redeploys.

A **template package's resources** — flows, agents, personas — re-import as
**drafts**. Nothing you ship activates itself. If your package `requires` a code
plugin, your users' upgrade path runs through their operator rather than through
your package; say so in your README.

## Upgrading the Tamtree you build against

Three commands, and the middle one is the point:

```sh
# 1. bump the base version
docker build --build-arg TAMTREE_VERSION=0.2.0 \
  -t registry.acme.internal/tamtree:0.2.0-acme.1 .

# 2. re-run your tests against the new contracts
uv run pytest tests

# 3. deploy, and watch the startup log
```

**Set up a nightly CI job in your repo** that installs the kit from Tamtree's
`main` branch and runs your contract tests. That turns any upstream change into a
red build in your repo weeks before it could become a production problem — which
is the whole benefit of the contracts being versioned rather than implied.

## See also

- [Manifest and capabilities](manifest-and-capabilities.md) — where
  `[contracts] sdk` sits, and everything else the manifest declares.
- [Publishing](publishing.md) — the operator's side of a version change.
- [Declarative extensions](declarative-extensions.md#changing-it-later) — the
  spec version rule in the context of the tier it governs.
