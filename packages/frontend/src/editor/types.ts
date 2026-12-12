/**
 * TS mirrors of the canonical schemas the editor speaks: §17.2 NodeManifest
 * (served by /api/node-types) and §17.10 FlowDefinition (what the editor
 * writes). Keep field names identical to the Python models — the JSON is
 * the contract, never a parallel format.
 */

export type PortType =
  | 'main'
  | 'error'
  | 'ai_model'
  | 'ai_tool'
  | 'ai_memory'
  | 'ai_knowledge'
  | 'ai_persona'
  | 'ai_skill'
  | 'ai_guardrail';

export interface PortSpec {
  name: string;
  type: PortType;
  required: boolean;
  max_connections?: number | null;
}

export interface ParamOption {
  value: string;
  label: string;
}

export interface ParamField {
  name: string;
  label: string;
  type:
    | 'string'
    | 'number'
    | 'boolean'
    | 'options'
    | 'multi_options'
    | 'json'
    | 'code'
    | 'credential'
    | 'agent_reference'
    | 'crew_reference'
    | 'loop_body_reference'
    | 'notice'
    | 'collection';
  default?: unknown;
  required?: boolean;
  description?: string | null;
  options?: ParamOption[] | null;
  /** §17.2: `{ show: { <paramName>: [<value>, …] } }` — render this field only
   *  when the named sibling param currently holds one of the listed values. */
  display_options?: { show?: Record<string, unknown[]> } | null;
  /** Which inspector section this field belongs in. Additive and optional: a
   *  node author who knows better than the fallback can say so here, next to
   *  the field. Everything without it is bucketed by `param-groups.ts` from
   *  the field's own shape, so no manifest has to change for the split to
   *  work. */
  group?: 'setup' | 'advanced';
  /** Names a loader in the frontend's `LOAD_OPTIONS_METHODS` registry. Still
   *  the right tool for a first-party lookup against Tamtree's own API; see
   *  `load_options` for third-party ones. */
  load_options_method?: string | null;
  /** §17.8/D-H4: a dropdown populated by calling the *vendor's* API, declared
   *  as a spec and resolved server-side. Opaque here — the browser never
   *  interprets it, it posts the form's current values and gets back options,
   *  which is what keeps templating enforcement in one server-side place. */
  load_options?: LoadOptionsSpec | null;
  /** An expression here can never resolve, so no expression affordances are
   *  offered: no ƒx toggle, no data picker, no pills — a plain box.
   *
   *  The rule is **"no run data is in scope for this value"**, not "read
   *  early". A webhook's `path` goes into the webhook registry at activation
   *  and a schedule's `cron` goes to Temporal; there is no run and nothing for
   *  `$json` to mean. "Only start when" and a poll's `items_path` are read at
   *  the same moment and are *not* flagged, because they do have data — the
   *  incoming payload, the fetched response. Declared per param by the node
   *  author, who is the one who knows what the value is measured against.
   *
   *  Deliberately not inferred from "is the picker empty?", which is true on a
   *  trigger today and stops being true the moment run-scoped variables land —
   *  quietly switching expressions back on for `path`. */
  literal_only?: boolean;
  /** Upper bound for a `number` param, checked when the flow is saved (a
   *  limit that holds whatever the author intends, like a Cloud Function
   *  step's 300 s sync ceiling). The input carries it as `max` too. */
  max_value?: number | null;
}

/** The declarative dynamic-dropdown spec (D-H4), as the browser sees it. Only
 *  `operation` is inspected client-side, and only to work out which sibling
 *  params it references so the query re-fetches when one of them changes. */
export interface LoadOptionsSpec {
  operation: Record<string, unknown>;
  value_key: string;
  label_key: string;
}

/** §17.2: a connector's account slot — `NodeInstance.credentials` maps the
 *  requirement's `type` to a stored credential id. */
export interface CredentialRequirement {
  type: string;
  required?: boolean;
  /** 2.17.0: what the form calls the slot; the type when empty. */
  label?: string;
  /** 2.17.0: when the slot applies, in `ParamField.display_options`' shape. */
  display_options?: { show?: Record<string, unknown[]> } | null;
}

export interface NodeManifest {
  name: string;
  display_name: string;
  description: string;
  category: string;
  /** §17.2 manifest version; a saved node pins it as `type_version` (DP-B/B5).
   *  Optional so older fixtures without one still typecheck. */
  version?: number;
  /** §17.8/H6 provenance: `declarative` marks a node authored as YAML in this
   *  workspace rather than installed as code. The palette badges it; nothing
   *  else branches on it (G9's rule). Absent on older fixtures ⇒ `code`. */
  tier?: 'code' | 'declarative';
  kind: 'action' | 'trigger' | 'ai_root' | 'ai_sub';
  /** §17.2: set when the plugin bundles a brand icon, in which case
   *  `/api/extensions/nodes/{name}/icon` serves it. The value is the author's
   *  package-relative path and is never dereferenced here — only its presence
   *  matters, since the server resolved and validated it at load. */
  icon?: string | null;
  inputs: PortSpec[];
  outputs: PortSpec[];
  params: ParamField[];
  /** Credential slots the node declares (may be absent on older fixtures). */
  credentials?: CredentialRequirement[];
  /** Contracts 2.9.0 (Step Workbench D8): what the step touches outside
   *  Tamtree, whether it can dry-run, and the params under which it is safe. */
  side_effecting?: boolean;
  supports_dry_run?: boolean;
  safe_when?: Record<string, unknown[]>;
}

/** The client twin of `NodeManifest.is_side_effecting` (plugin SDK). */
export function isSideEffecting(manifest: NodeManifest, params: Record<string, unknown>): boolean {
  if (!manifest.side_effecting) return false;
  const rules = Object.entries(manifest.safe_when ?? {});
  if (rules.length === 0) return true;
  return !rules.every(([name, values]) => {
    const declared = manifest.params.find((param) => param.name === name)?.default;
    const raw = params[name] ?? declared;
    if (typeof raw === 'string') {
      if (raw.includes('{{')) return false;
      return values.some((v) => typeof v === 'string' && v.toUpperCase() === raw.trim().toUpperCase());
    }
    return values.includes(raw);
  });
}

export interface NodeSettings {
  retry_on_fail: boolean;
  max_retries: number;
  on_error: 'stop' | 'continue' | 'error_output';
  timeout_s: number | null;
}

export interface NodeInstance {
  id: string;
  type: string;
  type_version: number;
  params: Record<string, unknown>;
  position: [number, number];
  settings: NodeSettings;
  credentials: Record<string, string>;
  /** Presentation only — the engine never reads this (same contract as
   *  `position`). Optional: stored drafts may predate it. */
  note?: string | null;
}

export interface Connection {
  from_node: string;
  from_port: string;
  to_node: string;
  to_port: string;
}

/** One §17.1 item as the editor sees it — the shape the output endpoint
 *  returns and the shape `pinned_data` stores (draft only, §17.10). */
export interface PinnedItem {
  json: Record<string, unknown>;
  binary?: Record<string, unknown> | null;
}

export type PinnedData = Record<string, PinnedItem[]>;

/** §17.10 flow-level settings. `error_flow_id` names a pipeline flow to run
 *  with the error details when a run of this flow fails (P9.2). */
export interface FlowSettings {
  error_flow_id?: string | null;
  /** Where each trigger's test fixture came from, keyed by node id — the source
   *  chip on the Test data card. Provenance is *about* the fixture rather than
   *  part of it, so it sits beside `pinned_data` rather than inside an item,
   *  and it is stripped wherever pins are stripped. A fixture with no entry
   *  predates the field and reads as entered by hand. */
  test_data_sources?: Record<string, TestDataSource>;
}

/** How a fixture was filled in. The four ways the card offers, and no fifth:
 *  a source nothing can produce would be a chip nobody could ever see. */
export interface TestDataSource {
  kind: 'manual' | 'previous_run' | 'captured' | 'last_delivery';
  /** The run the payload was taken from (`previous_run`). */
  run_id?: string | null;
  /** When it was recorded, ISO-8601 — "2h ago" is the useful half of a source. */
  at?: string | null;
}

/** One run-scoped variable the flow declares (§6.7 `$vars`). The type words are
 *  `ParamType`'s on purpose — the same four an author already knows from every
 *  node's config, with `json` covering lists and objects. */
export interface VariableSpec {
  name: string;
  type: 'string' | 'number' | 'boolean' | 'json';
  default?: unknown;
  description?: string | null;
}

export interface FlowDefinition {
  api_version: 'tamtree.dev/v1';
  flow_type: 'pipeline' | 'crew';
  nodes: NodeInstance[];
  connections: Connection[];
  nodes_in_order: string[];
  /** Pinned step outputs (P3.4): draft-only test data, stripped on publish. */
  pinned_data?: PinnedData;
  /** Optional — stored drafts may predate it (P9.2). */
  settings?: FlowSettings;
  /** Optional — stored drafts may predate it (Phase 6). Absent means none. */
  variables?: VariableSpec[];
}

/**
 * What a step's last run says about it.
 *
 * The first four are the canvas tile's vocabulary. The last two are the run
 * tree's, **added rather than forked** into a parallel enum (A2): `skipped` and
 * `failed` are the same idea to a reader whichever surface prints them, and two
 * vocabularies for one idea is how the tile and the tree end up disagreeing
 * about the run they are both describing.
 *
 * - `skipped` — the step never ran, because nothing came down its branch. It
 *   has been in `run_steps.status`'s enum all along; only the tree renders it,
 *   and `tileState` folds it into `idle`, which is what an untaken branch
 *   should look like on canvas.
 * - `stale` — the step was edited after the run that produced its result, so
 *   what is displayed is no longer what the flow would do. Derived in the
 *   client from the draft revision. It is never on the wire, and nothing may
 *   parse it out of a `status` field.
 */
export type RunStatus = 'idle' | 'running' | 'succeeded' | 'failed' | 'skipped' | 'stale';

export const DEFAULT_NODE_SETTINGS: NodeSettings = {
  retry_on_fail: false,
  max_retries: 3,
  on_error: 'stop',
  timeout_s: null,
};
