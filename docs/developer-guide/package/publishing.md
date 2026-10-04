# Publishing

*For: authors with something that works, and the operators who install it. ·
Assumes: [Code plugins](plugins.md) steps 1–5, or a template package you can
build.*

Three artifacts, three publish paths — and only one of them involves an
operator:

| Artifact | Ships as | Reaches an instance by |
|---|---|---|
| Template package | a zip | a workspace admin runs `tamtree template install` |
| Declarative extension | YAML inside that zip | the same import — no operator, no restart |
| Code plugin | a PyPI wheel | an **operator** builds it into the image and restarts |

The declarative paths are covered where they belong —
[Template packages](templates.md) and
[Declarative extensions](declarative-extensions.md). This page is the code
plugin's path, and the operator ceremony that surrounds it.

## Publish the wheel

Your plugin publishes to PyPI (or a private index) like any other Python
distribution. Fill in the marketplace metadata before you do:

```toml
[plugin]
name = "acme-tamtree-ext"
version = "1.0.0"
kinds = ["guardrail"]
license = "Apache-2.0"
publisher = "Acme Ltd"
homepage = "https://acme.example/tamtree"
repository = "https://github.com/acme/acme-tamtree-ext"
```

All four are optional and append-only (R10) — a manifest written before they
existed still validates — and the registry listing renders them. A non-SPDX
`license` string warns rather than refuses, but fix it: the licence is the first
thing an operator's review asks about, and [the verified
bar](#what-verified-will-mean-r7) makes it a gate.

Say in your README **which Tamtree contract range you support**. A consumer whose
operator runs an older instance has no other way to find out before the boot
refuses them.

!!! note "First-party plugins are not in the default install"

    Tamtree's own plugins live in
    [`plugins/`](https://github.com/tamtree/tamtree/tree/main/plugins), a sibling
    of `packages/`, and ship as optional extras — `pip install
    "tamtree-server[qdrant]"`. That is what keeps the microkernel claim literally
    true, and import-linter Rule 7 enforces the other half: no core package may
    import anything under `plugins/`.

    Your own plugin publishes to PyPI instead. The shape is identical; only the
    distribution channel differs.

## Build the image

For production an operator builds **one image**: the official Tamtree image with
your plugin installed on top. This file lives in *your* repo, and shipping it is
the most useful thing you can do for your users.

`Dockerfile`:

```dockerfile
ARG TAMTREE_VERSION=0.1.0
FROM ghcr.io/tamtree/tamtree:${TAMTREE_VERSION}

USER root
# The image's Python environment has no pip, so bring uv in to install.
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv
COPY . /src/acme-tamtree-ext
RUN uv pip install --python /app/.venv/bin/python --no-cache /src/acme-tamtree-ext \
 && rm -rf /src /usr/local/bin/uv
USER tamtree
```

Tag it naming both halves:

```sh
docker build --build-arg TAMTREE_VERSION=0.1.0 \
  -t registry.acme.internal/tamtree:0.1.0-acme.1 .
```

Deploy by pointing at your image instead of the official one:

```yaml
# values.yaml
image:
  repository: registry.acme.internal/tamtree
  tag: "0.1.0-acme.1"
```

The image's entrypoint is inherited, so one image still serves every role
(`api`, `worker`, `webhook`) exactly as the official one does.

**This is the clean separation.** Tamtree's git history and yours never touch.
Your version string says which Tamtree you built on and which build of your
plugin it carries.

## Lock down what can load

In production, set `TAMTREE_PLUGINS_ALLOWED` to a comma-separated list of plugin
names. Anything not listed is refused at startup **before any of its code runs**:

```sh
TAMTREE_PLUGINS_ALLOWED=acme-tamtree-ext
```

Unset means all installed plugins load. On Kubernetes, pass it through the
chart's escape hatch:

```yaml
extraEnv:
  - name: TAMTREE_PLUGINS_ALLOWED
    value: acme-tamtree-ext
```

`extraEnv` applies to every Tamtree role and wins over the chart's own ConfigMap
and Secret; anything carrying a credential belongs in `extraEnvFrom` instead,
because `values.yaml` ends up in your release, your git history and `helm get
values`.

Note also that `TAMTREE_DEV_PLUGINS_DIR` — the dev folder from
[step 5](plugins.md#step-5-see-it-running-in-the-studio) — is **refused outright
in production**. A production server with it set will not start. That is
deliberate: the dev folder must never become a way around the allowlist.

## Rolling a new version out

Declare → reconcile → verify, rather than edit-a-file-and-hope. Three routes and
two commands turn a plugin upgrade into a tracked deployment that **drops no
runs**:

| Step | What | Why it is safe |
|---|---|---|
| `POST /api/admin/plugin-set` | append a revision — a list of **pinned requirement lines** | Writing a revision **cannot cause code execution** (D-H8). It is rows in a table; code enters only at image build. |
| `tamtree plugin export-requirements` | render the declared set as a requirements file for the image build | `--check` exits 1 on drift, so a stale image is a red build |
| `make plugins-recycle` (or `helm upgrade` carrying the new set hash) | drain and recreate the components | The process restarts; your service doesn't — the proxy keeps serving across the recreate |
| `tamtree plugin rollout --wait` | confirm every component came back running it | Compares the declared set against what each process **actually loaded** |

The rollout view speaks in **distribution** names and versions, not manifest
names — a pinned requirement line is what it compares against, and only the
distribution answers in that vocabulary. Keep the two coherent.

An in-flight run keeps using the code it started with; the next run picks up the
new version. The full operator flow is
[Updating plugins without downtime](../../self-hosting/index.md#updating-plugins-without-downtime).

**The whole plugin-set surface is self-host only.** It refuses under the hosted
multi-tenant profile, because on shared Cloud a tenant's plugin choice would
execute in shared workers — which the SEC-G1 Cloud corollary forbids outright.
Its one Cloud role is Tamtree rolling an R7-verified plugin into its own image.

## Before you publish, probe it

A future marketplace submission will require a **passing probe** — the Test
button on your declarative extension, which runs one page of its operation
against the real vendor and shows what came back. Publish-gating is not built
yet, so treat it as the bar now rather than a formality later: an extension whose
`record_path` was never verified against a live response is the single most
common thing that installs cleanly and then does nothing. See
[See a response before you ship it](declarative-extensions.md#see-a-response-before-you-ship-it).

## What "verified" will mean (R7)

The verified-plugin program had no stated bar for a long time, which is worse
than a strict one: an author cannot aim at a criterion nobody wrote down. The
**initial** criterion, adopted as such and expected to tighten:

| Gate | Why this one |
|---|---|
| **OSI-permissive license** | The plugin ships inside a shared image; a copyleft or bespoke licence makes that a legal question rather than a review question. |
| **Zero external runtime dependencies** | Borrowed from n8n's community-node rule, and the single highest-leverage gate: a plugin's transitive dependencies are the shared image's supply chain, and they are what review cannot meaningfully audit. Vendor SDKs are what MCP servers and managed tools (R3) are *for*. |
| **Contract tests green** | `tamtree plugin test` against the SDK's conformance suite, under `mypy --strict`. Boot checks member *presence*; the suite is what catches a wrong signature. |
| **Manifest permissions minimal for the family** | A knowledge source asking for `database` is a review conversation, not an approval. |

Mechanical and auditable beats aspirational and vague: every line above can be
checked by a script, and a bar that can be checked is one an author can pass
without negotiating. Tightening later is easy; loosening is not, which is why
this starts strict.

**Verified plugins move on Tamtree's cadence, not yours** — they are baked into
the shared image after review, so a Cloud consumer's upgrade is a Tamtree release.
That is the trade for being installable on Cloud at all.

## See also

- [Versioning and compatibility](versioning.md) — what to pin, and
  what an upgrade does to your consumers.
- [Cloud extensibility](what-runs-where.md) — why the code tier needs an
  operator and the declarative tier does not.
- [Self-hosting](../../self-hosting/index.md#installing-plugins) — the operator's side in
  full.
