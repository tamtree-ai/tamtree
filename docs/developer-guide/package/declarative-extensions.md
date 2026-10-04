# Declarative extensions

Add a connector, step or trigger for a REST service with one YAML file, which installs while Tamtree runs and works on Tamtree Cloud.

!!! info "Before you start"
    For anyone connecting a REST service. Read [Package and share](index.md) first, and check a spec can describe what you need. Takes about 30 minutes.

## What it is

A declarative extension is one YAML file: a spec interpreted by a generic
core runtime that already ships in the image. No Python, no wheel, no restart,
no operator: it is data, so it installs at runtime through the ordinary
template-import pipeline and works on Tamtree Cloud exactly as it works on a
laptop.

```sh
tamtree new extension acme-tickets --declarative --family knowledge_sources
```

The worked example is the `acme-tickets` knowledge source in
[`examples/packages/support-triage-suite/`](https://github.com/tamtree/tamtree/tree/main/examples/packages/support-triage-suite),
which ships in the repo and is exercised by release-blocking CI.

Which families accept this tier is the tier column in
[Extension contracts](extension-contracts.md), and it is enforced:
`tamtree new extension --declarative --family vector_stores` refuses and says why.

## The spec

```yaml
apiVersion: tamtree.dev/v1
kind: KnowledgeSource
metadata:
  name: acme-tickets
spec:
  kind: acme-tickets              # the source_kind documents reference
  display_name: Acme Tickets
  version: 1                      # bump on every change (see "Changing it later")
  params:                         # the config form, same fields as a node's
    - {name: project, label: Project, type: string, required: true}
  credentials:
    - {type: api_key}             # declared here, bound at install
  operation:                      # interpreted by the shared declarative runtime
    url: https://api.acme.example/v2/projects/{param.project}/tickets
    auth: {kind: bearer, credential_field: api_key}
    pagination: {mode: cursor, cursor_param: cursor, cursor_path: meta.next_cursor}
    response: {format: json, record_path: data.items}
  records:                        # one record -> one indexable document
    id_key: id
    embed_keys: [subject, body]
    metadata_keys: [status, priority]
```

`params` is the **same `ParamField` vocabulary** a node manifest uses: see
[Manifest and capabilities](manifest-and-capabilities.md#params-is-the-node-vocabulary-reused).
One manifest shape across both tiers is what means the studio renders your form
with no source-specific frontend code.

### What `operation` can express

| Block | Options |
|---|---|
| `auth` | `header`, `query`, `basic` (needs `password_field`), `bearer`: with `credential_field` naming which field of the bound credential to inject |
| `pagination` | `none`, `page`, `offset`, `cursor`. Each mode requires its parameter (`cursor` needs both `cursor_param` and `cursor_path`). `page_size` ≤ 1000, `max_pages` ≤ 50 |
| `response` | `json`, `jsonl`, `csv`, `text`, `bytes`; `record_path` is a dot path and has no meaning for `text`/`bytes` |

Asking for more than the caps is refused at parse time, where you can see it,
rather than clamped at runtime on a server you cannot inspect.

## What is checked, and when

Everything above is checked when the spec is read, not when it runs. Otherwise the mistake would surface as a confusing error on somebody else's instance, days after they installed it:

- every `{param.x}` must name a declared param;
- `{credential.y}` requires a declared credential;
- a `{credential.*}` in the URL's scheme or host is refused outright: a
  redirect or a typo there would exfiltrate the secret itself;
- `{{` and `}}` escape literal braces, and a stray brace is an error rather than
  text that reaches the wire looking substituted.

## Give a field a real dropdown

A setting whose choices come from the vendor, such as "which project" or "which channel", declares how to fetch them, instead of asking the user for an id they would have to look up:

```yaml
  params:
    - name: project
      label: Project
      type: options
      load_options:
        operation:
          url: https://api.acme.example/v2/projects
          response: {record_path: values}
        value_key: id           # the record field stored in the config
        label_key: name         # the record field the user reads
```

The form posts its current values to resolve it, so one field can depend on
an earlier answer:

```yaml
    - name: board
      label: Board
      type: options
      load_options:
        operation: {url: "https://api.acme.example/v2/projects/{param.project}/boards"}
        value_key: id
        label_key: name
```

Pick a different project and the board list re-fetches; type in an unrelated
field and it does not. `{param.x}` must name a declared param, checked when the
spec is parsed like everywhere else. Pagination is capped at three pages: a list
that long wants a searchable field, not more pages, and the response is capped
at 500 options. Records missing `value_key` or `label_key` are skipped and
*counted*, and the count is shown, because a silently short list sends you
looking in the wrong place. So does an empty one after a failed fetch, which is
why a failure renders as an error and never as an empty dropdown.

`load_options_method` still exists and is not deprecated: it names a loader
compiled into Tamtree's own frontend, which is the right tool for listing
Tamtree's own objects (`listKnowledgeBases`). `load_options` is the tool for
listing the vendor's. Static `options` beat both.

## See a response before you ship it

Press **Test connection** on the source's config form, or call the endpoint
directly:

```sh
curl -X POST /api/extensions/knowledge_sources/acme-tickets/probe \
  -d '{"config": {"project": "SUP"}, "credential_id": "..."}'
```

It runs your operation, one page of it, through the same runtime an import uses (not a separate checker that could disagree with it), and returns up to five records:

```json
{"ok": true, "status": 200, "record_count_on_page": 37,
 "sample_records": [{"id": 1, "subject": "..."}]}
```

Get `record_path` wrong (everybody does, the first time) and it says so with
the keys that are actually there:

```json
{"ok": false, "status": 200,
 "detail": "response: record_path 'data.items' does not resolve — no 'data' in
            the response (available keys there: meta, results)"}
```

Pagination is forced to one page, so testing a source configured for ten makes
exactly one request. The URL goes through the same egress policy a real run
does: a probe is a normal call, not a way around it, and a private-range address
is refused here too. Samples are capped at five records and 16 KiB, with a
trailing `"...truncated"` marker when the list was shortened: never silently.

**Do this before you publish.** An extension whose `record_path` was never
verified against a live response is the single most common thing that installs
cleanly and then does nothing, which is why a passing probe is the bar
[Publishing](publishing.md#test-against-the-real-vendor-before-you-publish) sets.

## React to the vendor: a polling trigger

An action node runs when a flow reaches it. A trigger starts the flow: and
for most integrations that is where the value is. Give a `Node` resource a
`trigger` block instead of an `operation` and it lands on the palette as a
trigger:

```yaml
apiVersion: tamtree.dev/v1
kind: Node
metadata:
  name: acme-new-tickets
spec:
  kind: custom.acme-new-tickets
  display_name: New Acme ticket
  version: 1
  params:
    - { name: project, label: Project, type: string, required: true }
  trigger:
    operation:
      url: https://api.acme.example/v2/projects/{param.project}/tickets
      response: { record_path: data.items }
    interval_s: 300
    dedupe_key: id            # required — there is no keyless trigger
    cursor:                   # optional; omit for dedupe-only
      mode: newest_seen
      record_field: updated_at
      request_param: since
```

`dedupe_key` names the field that identifies a record across checks. It is
required because the fallback (hashing the whole record) re-fires whenever any
field changes, which is how a polling integration becomes a notification storm.

`cursor` is the efficient half, not the correct half. Without it every check
re-fetches the same window and drops what it has seen, which is right but
wasteful on a large feed. With `newest_seen`, the highest `record_field` seen so
far is sent back as `request_param` on the next check, so the vendor returns less.

### What you inherit, and what you cannot ask for

Everything that makes polling safe is the platform's and applies unchanged: the
first check baselines (it records what is there and starts nothing, so
activating over a feed of 10,000 rows does not start 10,000 runs), the newest
5,000 keys are remembered, a check returning more than that is refused rather
than tracked unreliably, *once per new item* is capped at 25 runs per check, a
failed check is recorded on the trigger and retried next interval, and every
request goes through the same egress policy as everything else.

`interval_s` is clamped to the instance minimum rather than refused: the
interval is yours, but the floor is the operator's.

Four things are deliberately not expressible in v1:

| Not available | Why |
|---|---|
| Backfill | The first check always baselines. Making that conditional would turn a guarantee into "unless the package asked otherwise". |
| REST hooks / subscribe-unsubscribe | Receiving a vendor callback safely needs an identity to point them at and a secret to verify with: that is not a field in a schema. |
| Opaque server cursors | Their expiry and gap behaviour are vendor-specific; that is the code tier's job. |
| Per-record transforms | Reshaping what fired is the flow's job. A trigger that also transformed would be two things. |

Test a trigger's operation with the same **Test** button an action node has: it
runs one page and shows you the records. It does not fire the trigger, so testing
never starts a run.

The platform side of triggers: activation, the trigger inbox, webhook responses
,  is [Triggers](../../user-guide/starting/triggers.md).

## Install it

```sh
tamtree template package <flow-id> --workspace <workspace-id> -o acme.zip
tamtree template install acme.zip --workspace <workspace-id>
```

Your extension travels inside a template package: that is the carrier for
the declarative tier, and it is why installing needs no operator. The import
pipeline secret-scans the package, installs it as a draft, asks for the
credential the resource declared, and gates promotion. Then the source is
selectable when creating a KB, and the studio renders its `params` through the
generic config form. See [Template packages](templates.md).

A brand icon travels the same way. Put an `icons:` map in `template.yaml`
alongside the existing `resources:` list: `{"<resource name>": "<package-relative
SVG path>"}`, and the import pipeline resolves, sanitizes and stores each
file the same run it secret-scans everything else, exactly the same size
(20 KB raw) and shape (square `viewBox`) rules as the code tier
(`docs/developer-guide/package/manifest-and-capabilities.md#icon`). It does go through
the import's secret scan: a malicious SVG is exactly the covert-channel
class that scan exists for, but it does not gate promotion the way a
credential-touching resource does: sanitization already strips anything
dangerous, and an icon carries no behavior, so it's live as soon as the
package installs rather than waiting on the promotion step.

## Changing it later

Every change to a published spec needs a higher version. Change anything (the address, the paging, the record mapping) and raise `version`; the
server refuses (422) a changed spec whose version stayed put, whether it arrives
over the API, over git sync or in a re-imported package. The message names the
installed version and the one to bump to.

Two things this deliberately does *not* do. It does not auto-bump: a server that
quietly renumbers your file legitimizes the exact silent mutation the rule exists
to surface. And it does not treat formatting as change: comparison is over the
validated spec, so reordering keys or writing out a default costs you nothing.

The full rule, including why going *down* is never allowed:
[Versioning and compatibility](versioning.md#declarative-extensions-raise-the-version-on-every-change).

## Clashes

A declarative extension may not shadow a code plugin of the same name: the install
is refused with a 422 naming the plugin. Code wins because an operator-installed
plugin is a more privileged, more deliberate act than a row of tenant data: but
the clash is always surfaced, never silent.

(Credential types are the deliberate exception: there a clash is an *error* for
both carriers, because neither is more authoritative and a silently shadowed type
would put a user's secret in a differently-shaped record than the form they
filled in.)

## Outgrowing the tier

A spec is the right home right up until it is not. Eject when you need something
the generic runtime does not carry:

- it is not a REST call: a vendor SDK, a database wire protocol, S3;
- it needs a library: a signature scheme, an OAuth refresh dance, a parser;
- the data needs work on the way through: reshaping, joining two calls,
  anything the response mapping cannot express.

Inverted, that is n8n's one-sentence rule: if it is an HTTP request with config
in and records out, keep the spec, because a spec needs no release to change.

```sh
tamtree extension eject --family knowledge_sources --name acme-tickets \
  --file knowledge-sources/acme-tickets.yaml --out ./acme-tickets
```

You get the same package `tamtree new plugin` scaffolds: same manifest, same
entry point, same conformance suite: pre-filled: your `ExtensionManifest`
copied across with `tier` flipped to `code` and the version carried over, the
`HttpOperationSpec` embedded as a module-level `SPEC`, and `fetch`/`execute`
written out against it, including the record mapping spelled out in Python
rather than interpreted. Read it, then change it, and continue in
[Code plugins](plugins.md).

`--file` reads the resource YAML; `--workspace <id>` reads an installed row.
Both go through one renderer, so they cannot produce different packages.

**The conversion is one-way.** Nothing reads the ejected Python back into a
spec, and nothing will: round-tripping would mean the code has to stay
expressible as a spec forever, which is the constraint you just left. Eject does
not delete the resource either: installs that already resolve it keep working
until you retire it deliberately (the generated `README.md` says how, and in
what order).

**The parity test is the safety net.** `tests/test_parity.py` freezes what the
*declarative* runtime produced for a sample record, computed at eject time by
the runtime your extension was actually running under. That is what makes
"behaviour-identical on day one" a checkable claim rather than a hope: keep it
passing while you refactor, and change it deliberately when you change behaviour
on purpose.

---

## A second code-tier example: in-process embeddings

[`plugins/tamtree-embeddings-fastembed/`](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-embeddings-fastembed)
is worth reading beside the Qdrant one, because it earns the code tier for a
different reason and ends up simpler in every dimension.

Qdrant needs code because it talks to a service in a shape the declarative HTTP
runtime cannot express. This one needs code because there is nothing to talk
to: the model is an ONNX graph loaded into the worker process. A declarative
`ModelProfile` is a provider, a model name and an endpoint, and there is no
endpoint, so the declarative tier is not slower here, it is simply unable.

Three things it shows that Qdrant does not:

- A plugin can declare no permissions at all. Its `tamtree-plugin.toml` has
  `permissions = []`, and that is the honest answer: nothing is reached, nothing
  is read, nothing is stored. A reviewer can confirm the whole security posture
  from one line, which is a property worth designing *for* rather than
  discovering afterwards.
- **A declared plugin setting, rather than a settings-allowlist entry.**
  `TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE` is declared in
  `[capabilities] settings` and resolved from the process environment. ⚠️ The
  prefix comes from `plugin_settings_prefix(name)` and is derived from the
  distribution name, so it carries `TAMTREE_` twice: a non-namespaced key
  is refused at boot, so this is not a free choice. Never add such a key to
  core's `Settings`; a test asserts none is there.
- Registration that needs no host. Qdrant returns early when
  `registrar.host` is `None`, because it has settings it cannot function without.
  This one registers anyway: an ephemeral registry (`seed`, template validation,
  a local `run`) can hold a working provider, and the cache directory falls back
  to the runtime's own default. Ask for a host when you genuinely need one.

Its `register()` returns quietly when the extra is absent, which is the same
shape Qdrant uses and the reason a default install can boot with neither: an
absent provider simply does not appear in the inventory, and the picker renders
from the inventory.

---

## Prior art

The two-tier split is not novel, and the places it was taken from are worth
reading if you are designing an extension rather than writing one:

- Zapier: trigger-first, with a one-way Visual Builder → CLI conversion.
  That conversion is the direct precedent for [eject](#outgrowing-the-tier), and
  the reason it is one-way.
- n8n: the declarative/programmatic node split, and the community-node rule
  of *zero external runtime dependencies* that the verified-plugin bar adopts.
- Airbyte: the low-code connector spec (declarative streams, pagination
  strategies, incremental sync), which is what a `trigger` cursor is a much
  smaller version of.

## Next

- [Template packages](templates.md): the carrier your spec ships inside.
- [Code plugins](plugins.md): the other tier, and where eject lands you.
- [What runs where](what-runs-where.md): why this tier is the only
  extension path a Cloud tenant can take today.
