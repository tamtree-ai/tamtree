# Versioning and compatibility

Choose what version to pin, know what Tamtree refuses at start-up or import, and keep an extension working for the people who rely on it.

!!! info "Before you start"
    For anyone shipping an extension that other people keep running. You should have something that works, and now need to promise it keeps working. Takes about 15 minutes.

## What it is

Three different things carry a version, and each follows its own rule:

| What | The version of | Rule | Checked |
|---|---|---|---|
| `[contracts] sdk` | the SDK contracts your code is built against | a caret range, pinned low | Tamtree refuses the plugin at start-up |
| `[plugin] version` | your package on PyPI | ordinary semver, your choice | not checked; it is information |
| `spec.version` | a declarative extension's content | must go up with every content change | the import is refused (`422`) |

## `CONTRACTS_VERSION`: the number that matters

The plugin SDK has one version for the whole contract: `tamtree_plugin_sdk.CONTRACTS_VERSION`, now 2.0.0, which is also the `tamtree-plugin-sdk` package's version. Your manifest states the range you built against:

```toml
[contracts]
sdk = "^2.0"
```

When Tamtree starts, it compares its own `CONTRACTS_VERSION` with your range, and refuses the plugin if it does not fit, naming both numbers. Nothing loads, so nothing half works.

To check what an installed SDK provides:

```sh
uv run python -c "import tamtree_plugin_sdk as k; print(k.CONTRACTS_VERSION)"
```

### How the range is read

Two forms are supported. Use the caret form:

| Range | Accepts | Notes |
|---|---|---|
| `^2.0` | any `2.x` from `2.0` up | the right choice for almost everyone |
| `^2.4` | any `2.x` from `2.4` up | shuts out 2.0 to 2.3 for no gain |
| `^0.3` | `0.3.x` only | below 1.0, the caret fixes both major and minor |
| `2.0.0` | exactly that | matches as a prefix: `2.0` also matches `2.0.7` |

!!! tip "Pin the contract version low"
    `^2.0` means "any 2.x, from 2.0 up". A server on contracts 2.4 accepts it, and so will 2.9 and every later 2.x, so Tamtree can be upgraded without touching your plugin. Pinning `^2.4` shuts out every 2.3 server and gains nothing, because 2.4 removes nothing 2.0 had.

    Raise the lower bound only when you use something newer. If you call a member added in 2.3, `^2.3` is correct. A guardrail that uses only what 2.0 had stays at `^2.0`.

### Only additions, in practice

Every release from 1.0.0 to 1.45.0 only added things. `packages/plugin-sdk/tamtree_plugin_sdk/_version.py` records each one, with a note on why a `^1.x` pin still loaded.

2.0.0 is the only break so far: separating the SDK from the kernel, when the contract moved into its own published package. Its entry lists every incompatible change, and [Migrating to contracts 2.0](migrating-to-2.0.md) is the checklist. A reviewer reads that file before agreeing to a version number.

What this protects you from:

- Version mismatches are caught when Tamtree starts, not halfway through a run. A plugin built for contracts the server does not provide is refused with a clear message.
- Within a major version, interfaces only grow: new optional fields, new methods with defaults, new enum values. Nothing is renamed or removed.
- Breaking changes come with a grace period. A replaced interface ships next to the old one for at least one minor release, with a deprecation warning, and both work during that time, so you have a full release cycle to move.

One exception has caught people. Several releases added members to `ExecutionContext`: `run_tool` (1.13.0), `variables` and `set_variable` (1.14.0), and `knowledge_search` and `check` (1.15.0). Tamtree passes that object to your step, so you only call it, and nothing changes for you. But if you wrote your own stand-in for it in tests instead of using `FakeExecutionContext`, your stand-in now needs those methods to pass `isinstance`. Use the SDK's stand-in and this never matters.

### Do not pin `tamtree-plugin-sdk` in `dependencies`

```toml
[project]
dependencies = ["tamtree-plugin-sdk"]     # no version constraint
```

Tamtree releases publish a Docker image and a Helm chart, not Python wheels, so the SDK is not on PyPI yet, and a constraint such as `>=1.0` fails to resolve. Without a constraint, whatever is installed satisfies it. The version rule lives in `[contracts] sdk`, which Tamtree checks at start-up; the dependency line is not checked.

## Your own package version

`[plugin] version` is yours, ordinary semver, and nothing enforces it. These read it:

- the start-up inventory, which records the name, version and manifest hash of every plugin each time Tamtree starts;
- the plugin set and `tamtree plugin rollout`, which compare a declared list of pinned requirement lines with what each process actually loaded. That comparison uses package (distribution) names and versions, not manifest names, so keep the two consistent;
- the marketplace listing, once there is one.

Version it for your users. Above all, say in your README which Tamtree contract range you support, because otherwise someone on an older instance finds out only when their plugin is refused.

## Declarative extensions: raise the version on every change

A published spec's `version` must go up whenever its content changes. Change the address, the paging, the record mapping, anything, and raise it. Tamtree refuses (`422`) a changed spec whose version did not change, whether it arrives over the API, Git sync or a re-imported package. The message names the installed version and the one to raise it to.

Every workflow that uses the extension finds it by name, so an edit without a new version would change what they do without anything in any record to show it.

Things to know:

- Tamtree never raises the version for you. Doing that quietly would hide exactly the change the rule exists to show.
- Formatting does not count as a change. Tamtree compares the validated spec, so reordering keys or writing out a default value costs nothing.
- The version can never go down, even with identical content, because users record the version they ran, and a version that moves both ways makes that record useless. Republishing identical content at a higher version is fine.

For now, Tamtree only records the version: a workflow or an import run notes the version it used, but nothing pins to one. Pinning per use is a question for the marketplace, and the record keeps it answerable.

`ExtensionManifest.version` and `KnowledgeSourceSpec.version` both default to 1, so every manifest and spec written before versions existed still validates.

## How each kind upgrades

The two halves of a package upgrade differently, which should shape which kind you choose, before it shapes what you promise anyone.

```mermaid
flowchart LR
    subgraph D["Declarative extension"]
        d1["Raise version"] --> d2["Import the package again"] --> d3["Live, no restart<br/>(also on Cloud)"]
    end
    subgraph P["Code plugin"]
        p1["New wheel"] --> p2["Rebuild the image"] --> p3["Restart workers<br/>(self-hosted only)"]
    end
```

A declarative extension upgrades by importing again: raise `version` and import the package. No restart, and it works on Cloud.

A code plugin upgrades with the image. Tamtree finds plugins through entry points when it starts, so a new version only reaches a running instance by rebuilding the image (or virtual environment) and restarting the workers. There is no hot reload and no automatic update, by design: a plugin that could install itself while Tamtree runs would break the rule that plugins only come from what an operator put in the image.

In practice:

- **Self-hosted:** rebuild, redeploy and restart, as three tracked steps. An operator declares the new version in the plugin set, runs `make plugins-recycle` (or `helm upgrade` with the new set's hash), and checks `tamtree plugin rollout` to confirm every component came back running it. Plan it as a deployment, but one that drops no runs: each process restarts while your service keeps serving. A run already going keeps the code it started with; the next run uses the new version. See [Publishing](publishing.md#roll-out-a-new-version) and [Updating plugins without downtime](../../self-hosting/index.md#updating-plugins-without-downtime).
- **Cloud:** you never upgrade a plugin, because plugins do not run inside Tamtree on Cloud at all ([What runs where](what-runs-where.md)). Verified plugins, once they exist, will move with the shared image, on Tamtree's schedule.

Neither kind updates itself. Nothing watches a registry for new versions and applies them; users import again, or their operator redeploys.

A template package's workflows, agents and personas import again as drafts, and nothing you ship turns itself on. If your package needs a code plugin, your users upgrade through their operator, not your package; say so in your README.

## Upgrade the Tamtree you build against

```sh
# 1. bump the base version
docker build --build-arg TAMTREE_VERSION=0.2.0 \
  -t registry.acme.internal/tamtree:0.2.0-acme.1 .

# 2. re-run your tests against the new contracts
uv run pytest tests

# 3. deploy, and watch the startup log
```

Step 2 is the one that matters. Also set up a nightly CI job in your repository that installs the SDK from Tamtree's `main` branch and runs your contract tests. Any upstream change then fails a build in your repository weeks before it could reach production, which is the reason contracts are versioned at all.

## Next

- [Manifest and capabilities](manifest-and-capabilities.md): where `[contracts] sdk` goes, and everything else the manifest declares.
- [Publishing](publishing.md): the operator's side of a version change.
- [Declarative extensions](declarative-extensions.md#changing-it-later): the spec version rule, in context.
