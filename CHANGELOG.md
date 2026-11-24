# Changelog

All notable changes to Tamtree are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The top `## [x.y.z]` heading is the version the release automation
(`.github/workflows/release.yml`) publishes; `scripts/check_release_version.py`
keeps it in sync with `pyproject.toml` and the Helm chart. Move items out of
**[Unreleased]** into a dated release section when cutting a tag (see
`RELEASING.md`).

## [Unreleased]

### Breaking

- **Self-host sign-up is closed after the first account (SEC7).** Without an
  invite, `POST /api/auth/register` now succeeds only while the instance has no
  users. Set `TAMTREE_ALLOW_OPEN_SIGNUP=true` to let anyone who can reach the
  instance make a workspace. Declaring the plugin set also needs an instance
  operator: an owner of the first workspace, or an address in
  `TAMTREE_INSTANCE_OPERATORS`.
- **The prod Compose overlay requires `POSTGRES_PASSWORD`.** An install that
  never set one was initialised with `tamtree`: set `POSTGRES_PASSWORD=tamtree`
  in `deploy/docker/.env` to boot, then rotate it.
- **Agents ask before sending data to an address they chose (SEC6).** After an
  agent reads web content, and from the first message of a run that came in
  from outside (a webhook, a form, a polled inbox), a call to `web_fetch`, an
  MCP tool or another egress tool waits for approval unless its URL appeared in
  content the agent did not write. `allow_autonomous` on the attachment opts a
  tool out. `CONTRACTS_VERSION` 2.15.0 adds `ToolSpec.egress` (additive).
- **A crew step in an externally triggered run gates side-effecting tools
  (SEC5).** Its child crew is now an untrusted-channel run, as a chat with an
  end user already was.

### Security

- The API and webhook processes no longer hold the schema owner's database
  credentials (R3). `tamtree db upgrade` creates the default workspace; Helm
  and the Compose scale overlay blank `TAMTREE_DATABASE_URL` for those roles.
  To use `TAMTREE_SHOW_ERROR_DETAILS`, give the API the owner URL again.
- Secure deployments name the session cookie `__Host-tamtree_session`; the old
  name is still read for one release (SEC8).
- After that release (v0.1.0-pre.2), a secure deployment no longer reads the
  old `tamtree_session` name, so a cookie a subdomain sets under it is ignored.
  A browser still holding only the old cookie signs in again once.
- A template package's decompressed size is capped at 20 MB in total (SEC8).
- Webhooks can be served from their own host: `TAMTREE_WEBHOOK_PUBLIC_URL`,
  `deploy/docker/caddy-sites/webhook-origin.caddy.example`, and Helm
  `ingress.webhookHost` (SEC9).

- **HTTP Request now fails the step on 4xx/5xx.** The step error gives the
  status, the first 300 characters of the response and the request ID when
  there is one, and in *Binary file* mode no attachment is stored. Before, an
  error status counted as success, so a refused download saved the error page
  as the file and the failure showed up a step later. This applies to existing
  steps too: a step saved before the new *On error status* setting reads as
  *Fail the step*. Set *On error status: Continue* to keep the old behaviour;
  the output (`status`, `headers`, `body`) is unchanged. `CONTRACTS_VERSION`
  is unchanged.

### Fixed

- **OAuth steps on the worker can store a refreshed token.** A YouTube or
  TikTok step whose token had expired, or was refused, refreshed it and then
  failed with *permission denied for table credentials*: the worker's database
  role could read credentials but not update them. Migration `1791100000`
  grants it `UPDATE` on the sealed blob (`data_enc`, `updated_at`) only.

- **HTTP Request keeps the query string in its URL.** With *Query parameters*
  empty, the step sent the URL without its `?…`, so a presigned S3 link reached
  S3 unsigned and was refused. A query in the URL and the *Query parameters*
  field are now merged, and the field wins on a name set in both.

### Changed

- **The budget gate reads a running month-to-date total (R5).** Admission and
  every step boundary used to sum the month's `usage_ledger` rows. A trigger now
  keeps `usage_month_totals` in the ledger insert's own transaction, and the
  daily partition tick re-sums it and corrects any drift (logged as
  `month_totals_corrected`). Migration `1795400000` backfills the current and
  previous month while it briefly holds a lock on `usage_ledger`. Months are UTC
  calendar months.
- **The Flows and Agents listings read a daily run rollup (R13).** Run counts,
  failures, last run, spend and the sparkline used to be grouped from raw
  `runs` and `usage_ledger` rows on every load. Triggers on both tables now
  keep `flow_run_days` (one row per flow version per UTC day) in the writing
  transaction, and the daily partition tick recomputes yesterday and today
  (logged as `flow_run_days_corrected`). Migration `1795500000` backfills 180
  days. Windows are now whole UTC days, today included, as the sparkline's
  always were, and spend counts on the day its run started. The median run time
  and the Agents *own spend* split still read the raw rows.
- **A trigger's test data has one home: Test with.** The trigger card shows
  and edits the selected test case's trigger data, or the flow's *Default*
  case when nothing is selected (the first data entered creates it). A
  selected past run's payload is shown read-only, and editing it saves a new
  test case. A draft's trigger pin moves into the Default case when the
  editor opens, as step pins already did. *Run* now starts from the selected
  case or run too, where it used to send the trigger's pin.

- **AWS role: *All* replaces *Both*.** *What the role is for* now offers
  *Lambda functions*, *Bedrock models*, *Storage (S3 buckets)* and *All*, in
  that order. *All* is one role with every purpose's permissions, from the new
  `tamtree-all-role.yaml`. Its S3 part is added only when you name buckets, so
  its command names none unless the connection lists them. The role is named
  `tamtree-functions-all-…`, under the existing `tamtree-functions-*` prefix, so
  `sts:AssumeRole` policies need no change. *Both* and its template,
  `tamtree-lambda-bedrock-role.yaml`, are gone. A role made from them keeps
  working, but its connection's setup page now opens on *Lambda functions*.
  Choose *All* to replace it. Operators who publish the templates for
  **Launch in AWS** should publish `tamtree-all-role.yaml` beside the others.

- **A Python Code step connects to an address, never to a name.** With
  network access on (*Full* or *Allowlist*), `sock.connect(("example.com", 80))`
  and `sendto` with a name are refused: the name resolved inside the call,
  after Tamtree's private-address check had passed, so a DNS answer that
  changed in between could reach a private address. `socket.create_connection`,
  `requests`, `httpx`, `urllib` and asyncio all look the name up first and are
  unaffected. Security audit B1 phase 2.

- **A Webhook Trigger shows its signing-secret box only when Verify sender
  checks one.** With *No check* the box is hidden unless a secret is already
  attached, so it can still be removed.

- **Each AWS role purpose has its own CloudFormation template.** *Lambda
  functions* hands out `tamtree-lambda-role.yaml`, *Bedrock models*
  `tamtree-bedrock-role.yaml` and *Both* `tamtree-lambda-bedrock-role.yaml`.
  Each holds that purpose's permissions only, and the download, the CLI command
  and the **Launch in AWS** link name the same file. A Bedrock role's command no
  longer carries `LambdaFunctions=false`. A stack redeployed from its new
  template updates in place: the role keeps its name and its logical ID.
  *Both* now has a stack and a role of its own, `tamtree-functions-bedrock-…`,
  where it used to take the Lambda stack's name. Deploying it no longer
  changes a connection's Lambda role; paste the new role's ARN. The name stays
  under `tamtree-functions-*`, so `sts:AssumeRole` policies need no change.
  `CONTRACTS_VERSION` is unchanged.
  **Operators:** publish the two new templates beside `tamtree-lambda-role.yaml`
  and republish that one. `TAMTREE_AWS_TEMPLATE_URL` stays as it is.

- **An AWS role connection remembers what its role is for.** The *What the role
  is for* choice is saved with the connection when you pick it, and step 2's
  command for finding the Role ARN follows it. Before, a reload put the page
  back on *Lambda functions*. A connection made earlier has nothing saved and
  opens on *Lambda functions* until you choose. For extension authors,
  `SetupChoice.field` names the credential field a step's choice is stored in
  (additive, part of `CONTRACTS_VERSION` 2.3.0). No migration: the value lives
  with the connection's other fields.

- **Credentials that take more than one form now guide you through their setup.**
  A credential type can declare its setup as numbered steps: what the new form
  asks, what to do outside Tamtree once it is saved, what to bring back, and a
  test. Every credential page renders those steps the same way. An **AWS role**
  connection now asks for a name and its region, then shows *1 · Create the
  role in AWS*, *2 · Connect the role* and *3 · Test the connection* in order.
  Its CLI commands carry that region, with a highlighted `<profile>` (and
  `<region>` if none was given), and step 2 says where to find the Role ARN.
  The edit page shows what is saved, a plain value as itself and a Role ARN or
  a secret masked, and saving sends only what changed, so replacing an API key
  no longer means retyping the rest.
  A half-set-up credential is listed as *setup not finished*, with a **Finish
  setup** link. OAuth's **Connect** moved into its own step. For plugin
  authors: `CredentialTypeSpec.setup`, and a new entry-point group,
  `tamtree.credential_setup`, for guidance that has to be computed.
  `CONTRACTS_VERSION` is 2.3.0 (additive): the credential schemas gain `setup`
  and `setup_pending`, field specs gain `masked`, and three routes are added:
  `GET /api/credentials/{id}/setup/{step}`, `GET /api/credentials/{id}/fields`
  and `PATCH /api/credentials/{id}/data`.
  See ADR 0008 and *Connecting to AWS with an AWS role* in the user guide.
- **⚠️ A Git skill import whose URL carries its own credential is now refused.**
  `https://ghp_xxx@github.com/acme/private.git` used to import: the URL was
  stored with the token stripped out, so the first clone worked and every update
  check afterwards ran anonymously and failed, with nothing anywhere saying the
  credential had been dropped. It also put the token in git's command line,
  which every other process on the box can read. The import now fails with a
  message pointing at the credential picker beside it. Bind a stored credential
  instead — see *Skills from a private Git repository* below.
- **⚠️ Deleting a skill that an agent has attached is now refused.** It used to
  succeed, taking the skill's whole version history with it and leaving every
  agent that had pinned a version pointing at nothing — a failure that only
  surfaced later, at run time. The delete now returns a conflict saying how many
  agents hold it, and the page tells you to remove it from each agent's Skills
  section first. Nothing else about delete changed: an unattached skill still
  deletes, history and all.
- **⚠️ The Qdrant vector store is now an optional extra.** It moved out of
  `tamtree-server` into its own distribution and installs with
  `pip install "tamtree-server[qdrant]"`. Behaviour is unchanged — same adapter,
  same collection layout, same data — but a plain install that previously picked
  it up from `TAMTREE_QDRANT_URL` **will not register it after upgrade**. Install
  the extra and restart; a KB pointed at `qdrant` without it now fails with a
  message naming the extra rather than a bare "unknown vector store". pgvector,
  the default, is unaffected.

### Added

- **Brand icons on the social upload steps.** YouTube, Facebook, Instagram and
  TikTok steps show their official logos, shipped in the plugin through
  `manifest.icon`. A plugin's brand icon may now reach its own gradients and
  clip paths with `url(#id)` (and use `fx`/`fy`/`fr` on a radial gradient);
  any `url(...)` that leaves the file is still refused at load.

- **Step Workbench: build and test a workflow one verified step at a time.**
  A step opens in a drawer over the canvas with its input, settings and
  output side by side. **Test step** runs that one step and leaves no run
  behind; **Continue from here** runs it and everything after it. *Test with*
  chooses the data (a test case or a past run) for all of them. Steps that
  send, charge or post dry-run in tests unless you allow them, and every step
  shows what it sent. Test cases are saved per workflow (with mocks, checks on
  any step, and a run-all against the draft), and step pins move into the
  workflow's *Default* test case. `CONTRACTS_VERSION` 2.8.0 → 2.9.0
  (additive: `side_effecting`, `supports_dry_run`, `safe_when` on the
  manifest; `dry_run()`, `report_sent()` on the execution context; `flow`
  on an `EvalSuite` resource and `fixture` on its cases, so a template
  package carries a workflow's own tests and installs them bound to it).
  Migrations `1791205000`, `1791210000`, `1791300000`.

- **A Cloud Function's own error code and "don't retry".** When a function's
  envelope error carries a `code`, the step error names it
  (`the function reported an error [check-failed]: …`) and the step's error
  record keeps it as `reported_code`. A function that sets `retryable: false`
  now fails its step on the first attempt instead of using the step's retry
  budget. A function that leaves `retryable` unset is retried as before. A
  step's Logs view also shows JSON log lines with `level` and `message` as
  findings rows, errors first. Plugin SDK 2.8.0: `StepExecutionError` takes
  keyword-only `retryable` and `code`, and the engine reads `retryable=False`
  as non-retryable. A step whose failure is routed on (`continue` or
  `error_output`) puts the findings it reported on the error item, beside
  `error`. A Cloud Function step's new *Check first* (**Check, then run** or
  **Only check**) sends `"check_only": true` first and stops at an error-level
  finding; the function confirms with `"checked": true`.
  Its new **Shapes** card has *Ask the function*, which sends
  `{"v": 1, "describe": true}` and fills `input_schema` and `output_schema`
  from the answer (`POST /api/functions/describe`). Running the step from the
  editor fills an empty one. The returned shape is what later steps offer.
  `CONTRACTS_VERSION` 2.7.0 → 2.8.0.
- **Move a tested workflow to production, and update it there.** *Export…*
  (editor menu, or a Workflows row) now downloads the **published** version by
  default — or the draft, or any earlier version — and can bring the
  evaluation suites that gate it. **Workflows → Import workflow** recognises a
  workflow it imported before and adds a new draft to it instead of a copy, so
  its triggers, webhook URL and run history stay; agents, skills, personas,
  policies and knowledge base settings from that import get a new version.
  The credentials and models chosen last time are filled in, files a *Load
  Asset* step reads travel with the workflow, Code step packages resolve
  without a re-save, and the import ends on a checklist with **Publish** one
  click away. An App step's App is required, not carried. CLI: `tamtree
  template package --version/--include-evals`, `tamtree template install
  --update`. Plugin SDK `CONTRACTS_VERSION` 2.6.0 → 2.7.0 (additive:
  `metadata.source`, `EvalSuite` and `Asset` kinds, `requires.apps`).
  Migration `1791200000`.

- **Plugin SDK 2.6.0: attachments that start outside Tamtree.** `BinaryRef`
  gains an optional `source` (`UrlSource` or `S3Source`) and `source_sig`, and
  `EnvelopeBinary` an optional `s3` location (`EnvelopeS3Location`). Tamtree
  reads a `source` only when `source_sig` is the platform's signature over it
  (`source_signature`), so an item a Code step builds can't make Tamtree fetch
  a URL or an object for it. Both fields are additive and `^2.0` pins load
  unchanged. A plugin that reads bytes with `get_binary` needs no change. One
  that reads `storage_key` straight from the store, which was never
  supported, finds nothing for such a ref until a step has read it. The
  `/v1` schema, the generated clients and `schemas/Flow.schema.json` carry the
  new fields. `CONTRACTS_VERSION` 2.5.0 → 2.6.0. ADR 0010.
  The first step that reads such an attachment fetches it, through the egress
  policy for a link or the named connection for S3, and keeps it in the run's
  scratch, so later reads cost nothing and the orphan sweep reclaims it.
  Saving one as an asset and showing one at an approval gate fetch it the same
  way. Set `TAMTREE_BINARY_SOURCE_KEY`, because without it these attachments
  are refused. `TAMTREE_EXTERNAL_BINARY_MAX_BYTES` caps them (default 512 MiB).

- **A Cloud Function reply's files become attachments.** Each entry under an
  item's `binary` becomes a file that a later step reads as `$binary.<name>`,
  for example *S3 — Put object* or another Cloud Function. It isn't copied into
  Tamtree until a step reads it. With the new *Files connection* (an AWS role
  made for Storage, or AWS S3 keys), an entry that also names an `s3` location
  is read from there, which lasts longer than its signed link. *Fetch reply
  files: Right away* copies every file before the step finishes, for links
  that expire quickly. `json._files` still carries the links for one more
  minor version, then goes.

- **Docker Compose passes `TAMTREE_BINARY_SOURCE_KEY` to the containers.**
  The compose file now lists it, along with `TAMTREE_EXTERNAL_BINARY_MAX_BYTES`
  and `TAMTREE_S3_GET_MAX_BYTES`, in `x-app-env`. Before this, setting them in
  `.env` had no effect. See *Files that functions return* in the Cloud
  Functions setup page.

- **Cloud Function steps send attachments.** An item's files reach the
  function under `binary`, each as a download `url` that lasts for *File links
  last* (default 15 minutes; up to 60 for a file read through an AWS role),
  plus its `s3` location when it has one. They used to refuse the step. A
  Tamtree that keeps its files on disk (`file://`) still refuses, because a
  function can't download from it. Plugin SDK: `ExecutionContext.binary_url`.

- **New step: *S3 — Create signed URL*.** It makes a time-limited link that
  downloads, or uploads, one S3 object, for a service that can't use your
  connection. Give it a bucket and key, or an attachment that is already in
  S3. Links last 1 minute to 60 minutes with an AWS role (signed from a
  session exactly as long as the link), or up to 7 days with access keys.
  Tamtree never logs the link. It shows in the step's output, so treat it as
  a password while it's valid.

- **S3 steps can use an AWS role, so no access keys are stored.** An *AWS role*
  connection has a new purpose, *Storage (S3 buckets)*, with its own template,
  `tamtree-storage-role.yaml`. It grants read, or read-write, on up to five
  buckets, optionally under one key prefix, plus a KMS key if you name one.
  *S3 — Get object*, *Put object* and *List objects* take either an *AWS S3*
  connection or an *AWS role* connection (exactly one) and gain a *Region*
  setting. A role connection never takes a custom endpoint. **Test** on a
  storage role also checks each bucket listed on the connection. S3's own
  refusals now name the operation and the object. *S3 — Get object* refuses
  an object larger than `TAMTREE_S3_GET_MAX_BYTES` (default 512 MiB) before
  downloading it. The role is named
  `tamtree-storage-…`, so a self-host whose Tamtree assumes roles by name
  prefix must add `arn:aws:iam::*:role/tamtree-storage-*` to that policy.
  `CONTRACTS_VERSION` is unchanged.

- **YouTube and TikTok uploads refresh a refused token and retry.** When the
  platform turns down an access token the core still thought was valid
  (revoked, cut short, a clock disagreeing), the step refreshes it once and
  retries before asking you to reconnect. Plugins get the same through
  `ctx.refresh_credential(type_, rejected)` (`CONTRACTS_VERSION` 2.5.0,
  additive); the refresh is serialized per credential, so a rotating refresh
  token (TikTok) is never spent twice.

- **The credential form folds fixed vendor values into "Advanced".** A field a
  credential type fills in by default — YouTube's and TikTok's OAuth URLs,
  scopes and check URL — no longer shows as a blank box to fill.

- **Social video upload (`tamtree-server[social]`).** A first-party plugin that
  uploads a workflow's rendered video straight to YouTube (Shorts), Facebook
  Reels, Instagram Reels and TikTok, with your own platform apps and tokens.
  Unreviewed apps land the video private, as a draft or in the creator's inbox,
  and each step's output links to where you finish the post.
- **OAuth credential types can rename the client id, and refreshes are
  serialized.** `CredentialTypeSpec.client_id_param` (default `client_id`) is
  the name sent in the authorize query and token form — TikTok's `client_key`.
  An OAuth token refresh now runs under a per-credential lock and re-reads the
  credential first, so two steps reading an expiring credential make one vendor
  call; vendors that rotate refresh tokens no longer lose the race.
  `CONTRACTS_VERSION` is 2.4.0.

- **A failed Code step says which line of its code broke.** The editor paints
  that line, and the result's "Line N of your code" takes you to it. The run
  page's trace and the step banner name it too. The marker clears on your
  first edit. For a flow run it only appears while the code is still the code
  that ran; otherwise the banner gives the number and says the code has changed
  since. Works for Python and JavaScript, except a JavaScript syntax error,
  which has no line to report. The step banner's "Open the failing …" link now
  opens the parameter a failed expression names. `step_complete` gains
  `error_line` and `code_hash`, and `run_failed` gains `field`. All three are
  optional. `CONTRACTS_VERSION` is unchanged.

- **Collect items and act on them once (Digest).** An *Add to Digest* step
  collects items from many runs under a digest name and a key; a *Digest
  Trigger* flow with the same name runs once per key with everything collected,
  after a quiet period (15 min by default), a maximum wait (60 min) or a number
  of items (100). The trigger panel lists waiting keys with *Release now*.
  Migration `1790900000_digest_items` adds the `digest_items` table;
  `CONTRACTS_VERSION` is unchanged. See ADR 0007 and *Collect items and act on
  them once* in the user guide.

- **Bedrock models can sign in through an AWS role.** A Bedrock model can choose
  a shared *AWS role* connection instead of storing an access key. Tamtree
  assumes the role with the connection's External ID and fetches fresh keys on
  every call, so long agent runs and large imports keep working. The setup
  screen's new *What the role is for* choice (Lambda functions, Bedrock models,
  Both) hands out the matching CloudFormation command. `CONTRACTS_VERSION` is
  2.2.0: the model schemas gain an optional `connection_id` and `credential`.
  See ADR 0006 and *Bedrock with an AWS role* in the user guide.
  **Operators:** republish the role template at `TAMTREE_AWS_TEMPLATE_URL`, and
  add `arn:aws:iam::*:role/tamtree-bedrock-*` to the `sts:AssumeRole` policy of
  Tamtree's AWS identity. A role made only for Bedrock is named
  `tamtree-bedrock-…`, and a policy that lists only `tamtree-functions-*`
  refuses it.

- **`metadata.catalog` on the template manifest.** An entirely optional block
  (`TemplateCatalog` in `tamtree_sdk`) carrying catalog display metadata —
  title, category, integrations, primitives, tags, summary, author, license,
  homepage, setup estimate. Additive per the §20.3 append-only policy: a
  `template.yaml` with no `catalog` block, or written before this change,
  still imports byte-identically. `metadata.publisher` (existing, R10) stays
  the trust-relevant field; `catalog` is display-only and must never feed a
  trust tier or sort.
- **Bring your own OpenSearch** — a knowledge base's vectors can live in your own
  OpenSearch cluster, self-managed or Amazon OpenSearch Service, configured **per
  workspace** rather than per deployment. It is the first bring-your-own store
  with both halves of hybrid retrieval done properly: HNSW k-NN for meaning and
  scored BM25 for keywords, fused with the same weighted RRF every Tamtree store
  uses, so the Keywords/Meaning control means the same thing it does on pgvector.
  Three authentication modes (basic, an API key header, AWS SigV4), all using
  credential types Tamtree already ships. Install with
  `pip install "tamtree-server[opensearch]"`; a default install is unchanged and
  still boots with pgvector only. A cluster behind a private CA is supported —
  point the connection at your PEM bundle — and
  `python -m tamtree_vectorstore_opensearch.configure` prepares a cluster and
  proves the whole retrieval round trip before you save a connection. OpenSearch
  Serverless is not supported yet, and the connection test says so rather than
  failing later.
- **Extension scaffolds** — `tamtree new plugin <name> --family <family>` renders
  a complete plugin distribution for any extension family, and `tamtree new
  extension <name> --declarative --family <family>` renders the YAML equivalent.
  Asking for a tier a family does not support is refused with the reason.
- **A per-protocol interface reference** in the plugin guide: every extension
  family and application hook with its members, signatures, registry key and
  contract-test base — checked against the live Protocols by a drift test.
- **Better plugin boot errors** — a refused registration now names the protocol
  member that is missing, rather than only the protocol.
- **Documented third-party plugin install** — a pinned
  `deploy/docker/third-party-plugins.txt` consumed by a Dockerfile stage, plus
  `TAMTREE_PLUGINS_ALLOWED`. Plugin install stays a build-time action; there is
  still no runtime install API.

- **Polling triggers** — a *Poll for new data* trigger checks any JSON endpoint
  on a schedule and starts runs for what's new, deduplicating against a durable
  per-trigger cursor. The first check baselines the feed, so activating over an
  endpoint that already lists thousands of rows starts nothing. Optional HTTP
  auth resolves from the credential store.
- **Schedule policies** — Schedule triggers choose what happens when a fire
  overlaps a still-running one (skip / queue one / run in parallel), how far
  back to catch up after an outage, and how much to spread their start time.
  Running in parallel does not raise the workspace's concurrent-run quota.
- **Ingress filters** — Webhook and poll triggers take an *Only start when*
  condition, checked per item before a run exists: an event that does not match
  costs nothing. A filter that errors lets the item through and records why,
  rather than silently discarding events.
- **Trigger activity** — every registered trigger reports its last fire, its
  counts, and its next check, on the canvas and in the step's panel. This is the
  only place a fire skipped by a run limit or budget becomes visible: those have
  no caller to answer with an error.
- **Trigger payload fields** — triggers can declare the fields they send (JSON
  Schema) and remember a sample of the last real fire, so "Insert data" offers
  real fields on the first step of a flow before it has ever run.
- **Webhook idempotency** — a webhook trigger can name a header whose value makes
  redeliveries safe: a repeat returns the original run instead of starting a
  second one.

- **A skills page you can work in** — skills got a full listing (cards or table,
  search, status/source filters, tabs, pinning) and a detail page that actually
  edits: name, description and a formatted instructions editor with a raw
  markdown escape hatch, version history, restore, and a save that publishes a
  version and re-runs the safety check. There is a new `docs/skills.md` guide
  covering the whole feature.
- **Write a skill by describing it** — "✨ Describe it" hands a model a sentence
  or two and returns a draft you review and edit before anything is stored;
  "Refine with AI" revises a skill through a chat turn, showing the diff before
  you apply it. Neither writes anything: a saved draft takes the ordinary create
  path and is scanned like text typed by hand. Point
  `TAMTREE_SKILL_GENERATOR_FLOW_ID` at a published pipeline that takes `prompt`
  and returns `skill_markdown` to replace the built-in generator with a workflow
  of your own.
- **Import skills from Git, a file, or a paste** — one dialog, three tabs, and
  the same scan funnel behind all of them. A git import records the repository,
  ref, folder and commit it came from, and the skill shows that provenance
  wherever it appears.
- **Skills from a private Git repository** — pick a stored Basic auth credential
  on the import dialog's Git tab and the clone, the daily update check and every
  update fetch all authenticate with it. The token reaches git through the
  subprocess environment: it appears in no command line, no log and no stored
  URL. Rotating the credential takes effect on the next check with nothing to
  re-import; deleting one that skills depend on is refused and names them. A
  stored credential is only ever sent to an allowlisted host — github.com,
  gitlab.com and bitbucket.org unless `TAMTREE_SKILL_CREDENTIAL_HOSTS` says
  otherwise, and an entry there may be written with a scheme or a port
  (`https://git.acme.com:8443`) as readily as bare. Only a Basic auth
  credential can be bound, and only to a git import: any other type is refused
  before it is decrypted rather than sent to a repository host as a password.
  Skills imported from a private repository *before* this release
  cannot have a credential attached after the fact: import the repository again
  with one selected. **Expect one "Update available" alert on each of them
  afterwards** — the commit recorded at their original import has never been
  refreshed, because their update checks have been failing since the day they
  landed. That is the check working for the first time, not a bad import.
- **Update alerts for imported skills** — Tamtree checks (at most daily, with one
  `git ls-remote` and no clone) whether the repository a skill came from has
  moved, and says so. **Review update** shows the real file-level diff before
  anything changes; importing publishes a new version that is scanned again, and
  attached agents keep the version they pinned until you re-attach.
- **A safety report you can act on** — the scan's findings now come with a
  severity, a plain-language explanation and a next step, plus a "what we
  checked" list. Advisory findings (`warn`/`info`) — a weak description, an
  over-long body, outside links, borderline injection wording — are shown and
  then got out of the way of: only blocking findings quarantine a skill, and
  quarantine still has no override.

## [0.1.0] - unreleased

First public release: an agent-first workflow orchestrator you can self-host.

### Added

- **Agent crews on the deepagents stack** — a lead agent that delegates to named,
  configured member subagents. Members carry their own tools and skills; a
  member's side-effecting tool passes the same human-in-the-loop approval gate
  on untrusted channels as the lead's. Parallel delegations in one turn run
  concurrently.
- **Pipelines** — a node canvas (triggers, connectors, control-flow, Code, a
  durable Wait timer) executed on Temporal for exactly-once, durable runs.
- **Model layer** — LiteLLM Router over 100+ providers (API and local), with
  per-workspace model profiles, tier routing, and a cascade for fallover; AWS
  Bedrock via per-workspace SigV4 credentials.
- **Editor: unified model picker** — AI steps show one grouped Model dropdown
  (Smart-routing tiers with plain-language hints + the workspace's model
  profiles and default) instead of a free-text profile name beside a separate
  tier field; an `{{ }}` value keeps working as a raw expression.
- **Editor: data pills** — text fields show upstream references as inline pills;
  an "Insert data" menu drops a step's field in (sourced from pinned data or the
  last test run) without hand-writing `{{ }}`. The stored expression is
  byte-identical to what the engine executes. A per-field `ƒx` toggle switches
  any text field between the pill view and a raw expression editor.
- **Tools & MCP** — tools execute through a `ToolRuntime` with idempotency keys;
  external MCP servers register by URL, and published flows are exposed as MCP
  tools.
- **Knowledge / RAG** — tenant-isolated knowledge bases with pgvector (Qdrant
  optional).
- **Guardrails & evals (WS4)** — inline and async guardrail tiers, eval suites,
  and a promotion gate that blocks publishing a flow version below its
  threshold. Chat surfaces retract content flagged by an async
  `retract_and_regenerate` decision.
- **Governance** — versioned skills with quarantine-until-scanned, workspace
  policies, a credential store (API key / basic / bearer / OAuth2), and an
  append-only audit log.
- **Embeddable chat widget (WS6)** — a dependency-free IIFE widget (< 50 kB gz)
  with origin-allowlisted, token-authenticated cross-origin access, streaming
  chat with crew memory, and file upload.
- **Public API** — a versioned `/v1` surface (scoped API keys, per-key
  concurrency + budget limits) including an SSE run stream.
- **Multi-tenant platform** — per-workspace RLS isolation, concurrent-run
  quotas, a budget kill-switch, and Git-based config sync (`tamtree pull/push/
  diff`).
- **Deployment** — a production Dockerfile, a `tamtree all` supervisor, a
  production Compose stack with profiles, and a Helm chart (per-role
  Deployments, KEDA worker autoscaling, bundled or external infra) with an S3
  object store for multi-node.
- **Plugin author kit** — the `tamtree-plugin-sdk` facade, a `tamtree plugin
  test` verb, and a worked guardrail-plugin example.

### Known limitations

- Crew member LLM spend inside subagents is not separately metered in this
  release (the ledger, per-key quotas, and the budget kill-switch account for
  the lead segment's spend); the subagent-visibility fix is an early v0.1.x
  item. See `ROADMAP.md`.
- Form & button widgets, template import/export pipelines, and online-quality
  sampling are v1.1 (the formats are frozen in v1.0). See `UNIFIED-ARCHITECTURE.md`
  §14.1.

[Unreleased]: https://github.com/tamtree/tamtree/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/tamtree/tamtree/releases/tag/v0.1.0
