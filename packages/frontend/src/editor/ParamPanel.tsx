/**
 * ParamPanel — the WS5 inspector (demo `.panel.side-right`) for the selected
 * step. Renders a control for every §17.2 `ParamField.type`, honors
 * `display_options.show` (a field appears only when a sibling param holds one
 * of the listed values), turns `load_options_method` into a dynamic dropdown,
 * and offers an expression stub: for text/code fields it lists the upstream
 * step names you can reference with `{{ }}`. Overlay primitives are Radix (see
 * planning/frontend-design-alignment.md — do not hand-roll selects).
 *
 * The panel is controlled: it reads the node's current `params` and reports
 * every edit up via `onChange`; the canvas owns the draft state.
 */

import { useQuery } from '@tanstack/react-query';
import { Copy, Play, Settings2, SlidersHorizontal, Trash2, X } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';

import { Button, Input, Label, Select, SelectContent, SelectItem, SelectTrigger, SelectValue, Slider, Switch } from '../components/ui';
import { FilterBuilder, type FilterMap } from '../components/knowledge/FilterBuilder';
import { listKnowledgeBases } from '../lib/knowledge';
import { cn } from '../lib/utils';
import { CodeEditor, type CodeLanguage } from './CodeEditor';
import { CodeGenSection, useCodeGen } from './CodeGenSection';
import { DeclarativeNodeTest } from './DeclarativeNodeTest';
import { CodeRunSection, useCodeRun, useSchemaInfer } from './CodeRunSection';
import { isKnowledgeBound } from './knowledge-nodes';
import { assetKindLabel, listAssets } from '../lib/assets';
import { importSnippet, listFlowPackages, type PackageSet } from '../lib/packages';
import { listCredentialTypes } from '../lib/credentials';
import type { StepContract, TriggerHealth } from '../lib/flows';
import { AgentReferenceControl } from './AgentReferenceControl';
import { CrewReferenceControl } from './CrewReferenceControl';
import { LoopBodyReferenceControl } from './LoopBodyReferenceControl';
import { CONTROL_CLASS, toText } from './controls';
import { nodeIdProblem } from './node-rename';
// The reusable half of the param renderers lives in `components/fields` so the
// extension config form (G9) uses these exact controls rather than a second
// implementation of the same `ParamField` vocabulary. Re-exported below because
// this module has been their import path since P2.6.
import {
  CredentialControl,
  JsonControl,
  SelectControl,
  isFieldVisible,
  parseJsonParam,
} from '../components/fields/paramFields';
import { ExpressionModeField } from './ExpressionModeField';
import { ModelPickerControl } from './ModelPickerControl';
import type { UpstreamRef } from './InsertDataMenu';
import { PANEL_TILE_ICON_SIZE, PANEL_TILE_RADIUS, PANEL_TILE_SIZE, tileFor } from './tiles';
import { TONE_DOT, healthBadge } from './trigger-health';
import { NodeIcon } from './node-icons';
import { NodeOutputPreview } from './NodeOutputPreview';
import { WebhookCaptureSection } from './WebhookCaptureSection';
import { NodeSettingsSection } from './NodeSettingsSection';
import { SchemaBuilder } from './SchemaBuilder';
import { KeyValueEditor } from './KeyValueEditor';
import { keyValueParam } from './key-value-params';
import { useStepContracts } from './use-step-contract';
import { groupParams, orderSetup, type FieldRowGroup } from './param-groups';
import { formatElapsed } from './run-progress';
import type { NodeRunState } from './run';
import type {
  CredentialRequirement,
  NodeInstance,
  NodeManifest,
  NodeSettings,
  ParamField,
  PinnedData,
} from './types';


export { isFieldVisible, parseJsonParam };

interface FieldControlProps {
  field: ParamField;
  value: unknown;
  upstreamNames: string[];
  onChange: (value: unknown) => void;
  /** Blur-time history commit (P10.22): text/expression fields update the draft
   *  live via `onChange` per keystroke but record one undo entry on blur. */
  onCommit?: () => void;
  /** P10.19 data pills (string params only). Optional so the Radix-select /
   *  JSON controls, which never see them, keep their narrower prop types. */
  nodeNames?: Record<string, string>;
  upstreamSteps?: UpstreamRef[];
  runId?: string;
  flowId?: string;
  pinnedData?: PinnedData;
  /** T3.8: the upstream steps' resolved contracts, keyed by node id — what the
   *  pill menu offers and what a pill's type is checked against. */
  contracts?: Record<string, StepContract | undefined>;
  contractsLoading?: boolean;
  /** Told when a data surface opens, so the panel fetches then. */
  onWantContracts?: () => void;
  /** CN1: language for a `code` param, read from the node's sibling `language`
   *  value (defaults to python). Only the Code node threads this. */
  codeLanguage?: CodeLanguage;
  /** CN3: `Cmd/Ctrl-Enter` inside the editor runs the code (T1.5). */
  codeOnRun?: () => void;
  /** CN7: opens the "Generate with AI" prompt bar (T4.2). */
  codeOnGenerate?: () => void;
}

/** The params that hold a schema (§17.12) and render as the typed-row builder
 *  rather than a JSON textarea: what a trigger sends, and what a step produces. */
const SCHEMA_PARAMS = new Set(['input_schema', 'output_schema']);

/** Param types whose control fires once per user action (select / switch /
 *  checkbox, or a textarea that already batches to blur): the change is its own
 *  undo entry. Every other type (string / code / number / unknown) edits text
 *  per keystroke, so it updates the draft live and commits one entry on blur. */
const COMMITS_ON_CHANGE = new Set<ParamField['type']>([
  'boolean',
  'options',
  'multi_options',
  'json',
  'collection',
  'credential',
  'agent_reference',
  'crew_reference',
  'loop_body_reference',
  'notice',
]);


/** The single control for one field, dispatched on `field.type`. */
function FieldControl(props: FieldControlProps) {
  const { field, value, upstreamNames, onChange } = props;
  switch (field.type) {
    case 'boolean':
      return (
        <Switch
          checked={Boolean(value)}
          onCheckedChange={onChange}
          aria-label={field.label}
        />
      );

    case 'number':
      return (
        <input
          type="number"
          className={CONTROL_CLASS}
          value={value == null ? '' : String(value)}
          onChange={(event) =>
            onChange(event.target.value === '' ? null : Number(event.target.value))
          }
        />
      );

    case 'options':
      return null; // routed to SelectControl by FieldRow; unreachable here

    case 'multi_options': {
      const selected = Array.isArray(value) ? (value as unknown[]) : [];
      return (
        <div className="flex flex-col gap-1.5">
          {(field.options ?? []).map((option) => {
            const checked = selected.includes(option.value);
            return (
              <label
                key={option.value}
                className="touch-row flex cursor-pointer items-center gap-2 text-sm text-ink"
              >
                <input
                  type="checkbox"
                  className="accent-brand"
                  checked={checked}
                  onChange={(event) =>
                    onChange(
                      event.target.checked
                        ? [...selected, option.value]
                        : selected.filter((v) => v !== option.value),
                    )
                  }
                />
                {option.label}
              </label>
            );
          })}
        </div>
      );
    }

    case 'json':
    case 'collection':
      return <JsonControl field={field} value={value} onChange={onChange} />;

    case 'code':
      return (
        <CodeEditor
          language={props.codeLanguage ?? 'python'}
          value={toText(value)}
          onChange={onChange}
          onRun={props.codeOnRun}
        />
      );

    case 'credential':
      return <CredentialControl value={value} onChange={onChange} />;

    case 'agent_reference':
      return <AgentReferenceControl value={value} onChange={onChange} />;

    case 'crew_reference':
      return <CrewReferenceControl value={value} onChange={onChange} />;

    case 'loop_body_reference':
      // The label comes from the field: the same picker is "Loop body" on the
      // Loop node and "Sub-workflow" on Run Sub-workflow.
      return <LoopBodyReferenceControl value={value} onChange={onChange} label={field.label} />;

    case 'notice':
      return null; // rendered as a callout by the row, no control

    case 'string':
      // `string` is routed to ExpressionModeField by FieldRow (it carries the
      // ƒx toggle state); this fallback keeps the switch total.
    default:
      return (
        <ExpressionControl
          field={field}
          value={value}
          upstreamNames={upstreamNames}
          onChange={onChange}
        />
      );
  }
}

/** One manifest-level credential slot (§17.2 `NodeManifest.credentials`): a
 *  labelled dropdown of the workspace credentials matching the slot's type,
 *  bound into `NodeInstance.credentials[type]` by the canvas. */
function CredentialSlotRow({
  requirement,
  value,
  onChange,
}: {
  requirement: CredentialRequirement;
  value: string | null;
  onChange: (credentialId: string) => void;
}) {
  const types = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });
  const label =
    types.data?.items.find((entry) => entry.type === requirement.type)?.display_name ??
    requirement.type;

  return (
    <div className="flex flex-col gap-1.5">
      <Label>
        {label}
        {(requirement.required ?? true) && <span className="ml-0.5 text-danger-ink">*</span>}
      </Label>
      <CredentialControl
        value={value}
        onChange={(next) => onChange(String(next))}
        credentialType={requirement.type}
        label={label}
      />
    </div>
  );
}

/** Load Asset picker (P14): the node's `asset_id` param renders as a dropdown
 *  of the workspace library — "use our logo in this flow" is a click, not an id
 *  paste. Same shape as the credential picker; the `name` field below stays for
 *  loading by name or an expression. */
function AssetPickerRow({
  field,
  value,
  onChange,
}: {
  field: ParamField;
  value: unknown;
  onChange: (name: string, value: unknown) => void;
}) {
  const assets = useQuery({ queryKey: ['assets', { limit: 500 }], queryFn: () => listAssets({ limit: 500 }) });
  const items = assets.data?.items ?? [];
  const selectedId = value == null ? '' : String(value);

  return (
    <div className="flex flex-col gap-1.5">
      <Label>{field.label}</Label>
      <Select value={selectedId || undefined} onValueChange={(next) => onChange('asset_id', next)}>
        <SelectTrigger aria-label={field.label}>
          <SelectValue placeholder="Choose an asset" />
        </SelectTrigger>
        <SelectContent>
          {items.map((asset) => (
            <SelectItem key={asset.id} value={asset.id}>
              {asset.name} ({assetKindLabel(asset.kind)})
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <p className="text-sm text-ink-3">
        {items.length === 0 && 'Nothing in your library yet. '}
        <Link to="/assets" className="font-semibold text-brand hover:underline">
          Open the Asset Library →
        </Link>
      </p>
    </div>
  );
}

/** P9.1/P9.3: "Indexes into <knowledge base>" — or "Searches" — above a
 *  KB-bound step's fields, with a link into the base.
 *
 *  Resolved from the same list the `kb_id` dropdown is fed by, so the two can
 *  never disagree, and rendered as a link because the next question after
 *  "which one?" is always "what is in it?".
 *
 *  Three states, all of them said plainly rather than left blank: no knowledge
 *  base chosen, one chosen that the list does not contain (deleted, or an
 *  expression this panel cannot resolve), and the ordinary case. A silent gap
 *  would read as "still loading" for as long as the author kept looking — which
 *  is exactly why the canvas card, read at a glance rather than configured,
 *  makes the opposite choice and shows nothing until it knows. */
function KnowledgeTargetNotice({ nodeType, kbId }: { nodeType: string; kbId: string | null }) {
  const bases = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });
  const name = bases.data?.items.find((kb) => kb.id === kbId)?.name;
  const writes = nodeType === 'tamtree.knowledge_upsert';

  return (
    <p className="rounded-btn bg-surface-2 px-3 py-2 text-sm text-ink-2">
      {!kbId ? (
        writes
          ? 'Choose a knowledge base — it decides how the text is split and which embedding model is used.'
          : 'Choose a knowledge base to search.'
      ) : name ? (
        <>
          {writes ? 'Indexes into' : 'Searches'}{' '}
          <Link to={`/knowledge/${kbId}`} className="font-semibold text-brand hover:underline">
            {name}
          </Link>
          .
        </>
      ) : bases.isPending ? (
        `${writes ? 'Indexes into' : 'Searches'} the knowledge base below.`
      ) : (
        'This knowledge base is no longer in your workspace — choose another one.'
      )}
    </p>
  );
}

/** Read a stored `network_hosts` param into editable strings. Accepts the plain
 *  list we write and the `{key, value}` row shape a hand-written flow might use,
 *  so neither form silently drops the hosts someone configured. */
function normalizeHostRows(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((entry) =>
    typeof entry === 'string'
      ? entry
      : entry && typeof entry === 'object' && 'value' in entry
        ? String((entry as { value: unknown }).value ?? '')
        : '',
  );
}

/** Read a stored `packages` param into editable rows. Accepts the object rows we
 *  write and bare strings, so a hand-written flow shows what it declared. */
function normalizePackageRows(value: unknown): { name: string; version: string }[] {
  if (!Array.isArray(value)) return [];
  return value.map((entry) =>
    typeof entry === 'string'
      ? { name: entry, version: '' }
      : {
          name: String((entry as { name?: unknown })?.name ?? ''),
          version: String((entry as { version?: unknown })?.version ?? ''),
        },
  );
}

/** CN6 Packages panel (T3.3): the rows a Code node declares, each with the
 *  status of the workspace's resolution and a copy-import affordance.
 *
 *  Status is polled rather than pushed because resolution is a save-time job:
 *  the row goes `resolving` when the flow is saved and flips later without the
 *  user doing anything, so a panel that only re-rendered on edit would sit on a
 *  stale "still working" forever. */
function PackagesControl({
  field,
  value,
  language,
  flowId,
  nodeId,
  onChange,
}: {
  field: ParamField;
  value: unknown;
  language: string;
  flowId: string | undefined;
  nodeId: string;
  onChange: (value: unknown) => void;
}) {
  const rows = normalizePackageRows(value);
  const [status, setStatus] = useState<PackageSet | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    if (!flowId || rows.length === 0) {
      setStatus(null);
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      try {
        const { items } = await listFlowPackages(flowId);
        if (cancelled) return;
        const mine = items.find((item) => item.node_id === nodeId) ?? null;
        setStatus(mine);
        // Stop as soon as there is nothing left to wait for.
        if (mine?.status === 'resolving') timer = setTimeout(poll, 2000);
      } catch {
        // A status read failing is not worth an error state in the panel; the
        // declared rows are still correct and the next save re-checks.
      }
    };
    void poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
    // Re-poll when the declared set changes, not on every keystroke.
  }, [flowId, nodeId, JSON.stringify(rows.map((r) => [r.name, r.version]))]);

  const commit = (next: { name: string; version: string }[]) =>
    onChange(next.map((row) => ({ name: row.name.trim(), version: row.version.trim() || null })));

  const resolvedFor = (name: string) =>
    status?.packages.find((p) => p.name === name)?.resolved_version ?? null;

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <Label>{field.label}</Label>
        {rows.length > 0 && status && <PackageStatusChip status={status.status} />}
      </div>

      {rows.length === 0 && (
        <p className="text-sm text-ink-3">
          No packages yet — add one to import a public PyPI or npm library.
        </p>
      )}

      {rows.map((row, index) => {
        const resolved = resolvedFor(row.name);
        const snippet = importSnippet(row.name, language);
        return (
          <div key={index} className="flex flex-col gap-1">
            <div className="flex items-start gap-1.5">
              <input
                aria-label={`Package name ${index + 1}`}
                placeholder="package name"
                className={cn(CONTROL_CLASS, 'font-mono text-sm', 'flex-1')}
                value={row.name}
                spellCheck={false}
                onChange={(event) =>
                  commit(rows.map((r, i) => (i === index ? { ...r, name: event.target.value } : r)))
                }
              />
              <input
                aria-label={`Package version ${index + 1}`}
                placeholder="latest"
                className={cn(CONTROL_CLASS, 'font-mono text-sm', 'w-24')}
                value={row.version}
                spellCheck={false}
                onChange={(event) =>
                  commit(
                    rows.map((r, i) => (i === index ? { ...r, version: event.target.value } : r)),
                  )
                }
              />
              <button
                type="button"
                aria-label={`Remove package ${index + 1}`}
                className="touch-target shrink-0 rounded-sm border border-line-2 px-2 py-[7px] text-sm text-ink-3 hover:bg-surface-2"
                onClick={() => commit(rows.filter((_, i) => i !== index))}
              >
                ✕
              </button>
            </div>
            {row.name && (
              <div className="flex items-center gap-2 pl-0.5">
                {resolved && !row.version && (
                  <span className="text-xs text-ink-3">locked to {resolved}</span>
                )}
                <button
                  type="button"
                  className="touch-target text-xs font-semibold text-brand-ink hover:underline"
                  onClick={() => {
                    void navigator.clipboard?.writeText(snippet);
                    setCopied(row.name);
                    setTimeout(() => setCopied(null), 1500);
                  }}
                >
                  {copied === row.name ? 'Copied' : 'Copy import'}
                </button>
                <code className="truncate font-mono text-xs text-ink-3">{snippet}</code>
              </div>
            )}
          </div>
        );
      })}

      <button
        type="button"
        className="touch-target self-start rounded-btn border border-line-2 px-2.5 py-1 text-sm font-semibold text-ink-2 hover:bg-surface-2"
        onClick={() => commit([...rows, { name: '', version: '' }])}
      >
        + Add package
      </button>

      {status?.status === 'failed' && status.error && (
        <p className="text-sm text-danger-ink">{status.error}</p>
      )}
      {field.description && <p className="text-sm text-ink-3">{field.description}</p>}
    </div>
  );
}

function PackageStatusChip({ status }: { status: PackageSet['status'] }) {
  const label =
    status === 'ready' ? 'Ready' : status === 'failed' ? "Couldn't install" : 'Setting up…';
  return (
    <span
      className={cn(
        'rounded-sm px-1.5 py-[2px] text-xs font-semibold',
        status === 'ready' && 'bg-positive-soft text-positive-ink',
        status === 'failed' && 'bg-danger-soft text-danger-ink',
        status === 'resolving' && 'bg-surface-2 text-ink-3',
      )}
    >
      {label}
    </span>
  );
}

/** D-CN8 egress for the Code node: the level, the host rows that only matter at
 *  `allowlist`, and the warning that full access carries. Rendered as one section
 *  because the three only make sense together — a level select on its own leaves
 *  people wondering where to type the websites. */
function NetworkControl({
  field,
  level,
  hosts,
  onChange,
}: {
  field: ParamField;
  level: string;
  hosts: unknown;
  onChange: (name: string, value: unknown) => void;
}) {
  const rows = normalizeHostRows(hosts);
  const commit = (next: string[]) => onChange('network_hosts', next);
  return (
    <div className="flex flex-col gap-1.5">
      <Label>{field.label}</Label>
      <SelectControl
        field={field}
        value={level || 'off'}
        onChange={(value) => onChange('network', value)}
      />
      {level === 'allowlist' && (
        <div className="flex flex-col gap-2 pt-1">
          {rows.length === 0 && (
            <p className="text-sm text-ink-3">
              No websites yet — your code can’t reach anything until you add one.
            </p>
          )}
          {rows.map((host, index) => (
            <div key={index} className="flex items-start gap-1.5">
              <input
                aria-label={`Allowed website ${index + 1}`}
                placeholder="api.example.com"
                className={cn(CONTROL_CLASS, 'font-mono text-sm', 'flex-1')}
                value={host}
                spellCheck={false}
                onChange={(event) =>
                  commit(rows.map((row, i) => (i === index ? event.target.value : row)))
                }
              />
              <button
                type="button"
                aria-label={`Remove website ${index + 1}`}
                className="touch-target shrink-0 rounded-sm border border-line-2 px-2 py-[7px] text-sm text-ink-3 hover:bg-surface-2"
                onClick={() => commit(rows.filter((_, i) => i !== index))}
              >
                ✕
              </button>
            </div>
          ))}
          <button
            type="button"
            className="touch-target self-start rounded-btn border border-line-2 px-2.5 py-1 text-sm font-semibold text-ink-2 hover:bg-surface-2"
            onClick={() => commit([...rows, ''])}
          >
            + Add website
          </button>
          <p className="text-sm text-ink-3">
            Subdomains are included. In Python this is a best-effort check; in JavaScript the
            runtime enforces it.
          </p>
        </div>
      )}
      {level === 'full' && (
        <p className="text-sm text-warn-ink">
          Your code can reach any address this server can, including internal ones. Prefer listing
          just the websites you need.
        </p>
      )}
      {level !== 'full' && field.description && (
        <p className="text-sm text-ink-3">{field.description}</p>
      )}
    </div>
  );
}

interface ExpressionControlProps extends FieldControlProps {
  multiline?: boolean;
}

/** Expression editor stub: a mono text/code field that lists the upstream step
 *  names you can pull data from with `{{ }}`. Real completion lands later; this
 *  gives the hint the demo shows ("From Tidy order data: total · customer"). */
function ExpressionControl({ value, upstreamNames, onChange, multiline }: ExpressionControlProps) {
  const mono = 'font-mono text-sm';
  return (
    <div>
      {multiline ? (
        <textarea
          rows={5}
          className={cn(CONTROL_CLASS, mono, 'leading-relaxed')}
          value={toText(value)}
          spellCheck={false}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <input
          className={cn(CONTROL_CLASS, mono)}
          value={toText(value)}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {upstreamNames.length > 0 && (
        <p className="mt-1.5 text-sm text-ink-3">
          Insert data with <code className="font-mono text-ink-2">{'{{ }}'}</code> from{' '}
          {upstreamNames.join(' · ')}
        </p>
      )}
    </div>
  );
}

/** P10.18: the AI steps' `model_profile` (+ optional `model_tier`) pair
 *  renders as one unified picker row; the tier row is suppressed by the panel.
 *  Detection is by param name — any node using the convention gets it. */
function ModelPickerRow({
  field,
  profileValue,
  tierValue,
  hasTier,
  onChange,
}: {
  field: ParamField;
  profileValue: unknown;
  tierValue: unknown;
  hasTier: boolean;
  onChange: (name: string, value: unknown) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label>{field.label}</Label>
      <ModelPickerControl
        profileValue={profileValue}
        tierValue={tierValue}
        hasTier={hasTier}
        onChange={onChange}
      />
      <p className="text-sm text-ink-3">
        {hasTier
          ? 'Smart routing picks the best model for the tier and falls back automatically. Picking a specific model pins it.'
          : (field.description ?? 'Blank uses the workspace default.')}
      </p>
    </div>
  );
}

/** P2.2 (D-K1): the RAG node's `alpha` renders as the "Keywords ↔ Meaning"
 *  slider the playground and the KB's own retrieval card already use, rather
 *  than as the bare number box its `number` type would otherwise get.
 *
 *  A number between 0 and 1 is exactly the value nobody can guess the effect of
 *  by typing — the slider makes the two ends of the scale legible, which is the
 *  whole of BC's plain-language rule applied to one field. The manifest already
 *  labels it and already hides it outside hybrid mode
 *  (`display_options.show.mode`), so this row supplies presentation only.
 *
 *  `null` is a real value here and not merely "unset": it means *use the
 *  knowledge base's own balance*, so the row keeps a way back to it once the
 *  slider has been moved. */
function AlphaSliderRow({
  field,
  value,
  onInput,
  onCommit,
}: {
  field: ParamField;
  value: unknown;
  onInput: (value: unknown) => void;
  onCommit: () => void;
}) {
  const alpha = typeof value === 'number' ? value : null;
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <Label>{field.label}</Label>
        {alpha !== null && (
          <button
            type="button"
            onClick={() => {
              onInput(null);
              onCommit();
            }}
            className="touch-target text-xs font-semibold text-brand hover:underline"
          >
            Use the knowledge base&rsquo;s balance
          </button>
        )}
      </div>
      <Slider
        aria-label="Keywords to Meaning"
        min={0}
        max={1}
        step={0.05}
        value={[alpha ?? 0.5]}
        onValueChange={([next]) => onInput(next)}
        // A drag is one edit, not forty: the intermediate values update the
        // draft live and the release records the single history entry, which is
        // the same bargain the text fields strike on blur (P10.22).
        onValueCommit={onCommit}
      />
      <div className="flex justify-between text-xs text-ink-3">
        <span>Keywords</span>
        <span>
          {alpha === null
            ? 'Knowledge base default'
            : `${Math.round(alpha * 100)}% meaning`}
        </span>
        <span>Meaning</span>
      </div>
      {field.description && <p className="text-sm text-ink-3">{field.description}</p>}
    </div>
  );
}

/** P4.2 (D-K10): the RAG node's `filters` renders as the same key/value builder
 *  the knowledge base's own retrieval card and the playground use, fed by that
 *  KB's real metadata keys.
 *
 *  The JSON editor stays reachable rather than being replaced. A filter is
 *  often the one thing in a flow that *should* come from upstream data —
 *  `{"customer": "{{ steps.lookup.id }}"}` — and a key/value builder cannot
 *  express an expression that produces the whole object. So the two modes are
 *  explicit: an object edits as rows, a string edits as text, and the toggle
 *  says which is which rather than leaving the author to discover that typing a
 *  brace made the rows disappear. */
function FiltersRow({
  field,
  kbId,
  value,
  onChange,
}: {
  field: ParamField;
  kbId: string | null;
  value: unknown;
  onChange: (name: string, value: unknown) => void;
}) {
  const asExpression = typeof value === 'string';
  const filters =
    !asExpression && value !== null && typeof value === 'object' && !Array.isArray(value)
      ? (value as FilterMap)
      : {};

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <Label>{field.label}</Label>
        <button
          type="button"
          onClick={() => onChange('filters', asExpression ? {} : '')}
          className="touch-target text-xs font-semibold text-brand hover:underline"
        >
          {asExpression ? 'Use the filter builder' : 'Use an expression'}
        </button>
      </div>
      {asExpression ? (
        <JsonControl field={field} value={value} onChange={(next) => onChange('filters', next)} />
      ) : (
        <FilterBuilder
          // Remounted per knowledge base: the builder seeds its rows once, and
          // carrying another KB's half-typed keys across the switch would
          // suggest fields this one has never had.
          key={kbId ?? 'no-kb'}
          value={filters}
          onChange={(next) => onChange('filters', next)}
          kbId={kbId}
          idPrefix="node-filter"
        />
      )}
      {field.description && <p className="text-sm text-ink-3">{field.description}</p>}
    </div>
  );
}

/** Per-string-field ƒx toggle (P10.20) — flips the pill view to a raw
 *  expression editor. Render-mode only; never persisted. */
function FxToggle({ pressed, onToggle }: { pressed: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      aria-label="Edit as expression"
      title="Edit as expression"
      onClick={onToggle}
      className={cn(
        'touch-target rounded-sm border px-[7px] py-[1px] font-mono text-xs font-semibold',
        pressed
          ? 'border-brand-soft-2 bg-brand-soft text-brand-ink'
          : 'border-line-2 text-ink-3 hover:bg-surface-2',
      )}
    >
      ƒx
    </button>
  );
}

/** One labelled row: label, required marker, the control, and help text. */
function FieldRow(props: FieldControlProps) {
  const { field } = props;
  // ƒx (raw-expression) mode for string fields — transient; the per-node key on
  // FieldRow resets it when the selected node changes (invariant I1).
  const [fxMode, setFxMode] = useState(false);
  if (field.type === 'notice') {
    return (
      <div className="flex gap-2 rounded-btn border border-line bg-surface-2 px-3 py-2.5 text-sm text-ink-2">
        <span aria-hidden>💡</span>
        <div>{field.description ?? field.label}</div>
      </div>
    );
  }

  const isBoolean = field.type === 'boolean';
  const isString = field.type === 'string';
  // `options`, and any field with a dynamic `load_options_method`, use the
  // Radix Select; `multi_options` renders its own checkbox list.
  const useSelect =
    field.type === 'options' ||
    (field.type !== 'multi_options' && Boolean(field.load_options_method));
  const control = useSelect ? (
    <SelectControl field={field} value={props.value} onChange={props.onChange} />
  ) : isString ? (
    <ExpressionModeField
      ariaLabel={field.label}
      paramType={field.type}
      value={props.value}
      onChange={props.onChange}
      fxMode={fxMode}
      nodeNames={props.nodeNames}
      upstreamSteps={props.upstreamSteps}
      upstreamNames={props.upstreamNames}
      contracts={props.contracts}
      contractsLoading={props.contractsLoading}
      onWantContracts={props.onWantContracts}
    />
  ) : (
    <FieldControl {...props} />
  );

  if (isBoolean) {
    return (
      <div className="flex items-start justify-between gap-3" onBlur={props.onCommit}>
        <div>
          <Label>{field.label}</Label>
          {field.description && (
            <p className="mt-0.5 text-sm text-ink-3">{field.description}</p>
          )}
        </div>
        <div className="pt-0.5">{control}</div>
      </div>
    );
  }

  const label = (
    <Label>
      {field.label}
      {field.required && <span className="ml-0.5 text-danger-ink">*</span>}
    </Label>
  );
  // CN7/T4.2: generation sits on the code field's own header, next to what it
  // writes into — not in the panel chrome, where it would read as a step-level
  // action rather than "write this box for me".
  const codeHeader = field.type === 'code' && props.codeOnGenerate && (
    <div className="flex items-center justify-between gap-2">
      {label}
      <button
        type="button"
        onClick={props.codeOnGenerate}
        className="touch-target flex items-center gap-1 rounded-sm px-1.5 py-[3px] text-sm font-semibold text-brand-ink hover:bg-brand-soft"
      >
        ✦ Generate with AI
        <span className="rounded-sm bg-brand-soft px-1 text-xs font-bold tracking-wide uppercase">
          Beta
        </span>
      </button>
    </div>
  );
  return (
    // onBlur (focusout) bubbles from the inner control: text/expression fields
    // record their single history entry here, on the P10.22 commit boundary.
    <div className="flex flex-col gap-1.5" onBlur={props.onCommit}>
      {isString ? (
        <div className="flex items-center justify-between gap-2">
          {label}
          <FxToggle pressed={fxMode} onToggle={() => setFxMode((m) => !m)} />
        </div>
      ) : (
        (codeHeader || label)
      )}
      {control}
      {field.description && field.type !== 'code' && field.type !== 'string' && (
        <p className="text-sm text-ink-3">{field.description}</p>
      )}
    </div>
  );
}

/** T1.5 — the three tabs, in the order the work happens. */
type PanelTabId = 'configure' | 'test' | 'advanced';

const TABS: { id: PanelTabId; label: string; icon: typeof Play }[] = [
  { id: 'configure', label: 'Configure', icon: SlidersHorizontal },
  { id: 'test', label: 'Test', icon: Play },
  { id: 'advanced', label: 'Advanced', icon: Settings2 },
];

/** One tab: icon and label, with the active indicator drawn as a border on the
 *  button itself rather than as a sliding element — the tab bar is three items
 *  wide and a shared indicator would be one more thing to keep in sync with a
 *  set that changes when a node has no Advanced section. Motion is the token
 *  transition; `prefers-reduced-motion` is handled globally. */
function PanelTab({
  id,
  label,
  icon: Icon,
  active,
  onSelect,
}: {
  id: PanelTabId;
  label: string;
  icon: typeof Play;
  active: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      role="tab"
      id={`step-tab-${id}`}
      aria-selected={active}
      aria-controls={`step-panel-${id}`}
      onClick={onSelect}
      className={cn(
        'touch-target -mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-[650] transition-colors duration-fast ease-standard',
        active
          ? 'border-brand text-brand-ink'
          : 'border-transparent text-ink-3 hover:border-line-2 hover:text-ink',
      )}
    >
      <Icon className="size-4" aria-hidden />
      {label}
    </button>
  );
}

/** T1.4 — one row of the fields list: a single full-width field, or a pair of
 *  short controls side by side once the panel is wide enough to hold them.
 *
 *  A **container** query, not a breakpoint: the inspector is a dock whose width
 *  the window cannot see, so the question "is there room for two?" can only be
 *  asked of the body itself. The same reasoning `DETAIL_GRID` records for the
 *  detail pages. The threshold is the body's own width at the panel's usual
 *  size, not at its floor: at 360px the answer is "no" and every field runs
 *  full-width, which is the point of asking the body rather than the window. */
function FieldRowGroupView({ row, children }: { row: FieldRowGroup; children: React.ReactNode }) {
  if (row.length < 2) return <>{children}</>;
  return (
    <div className="grid grid-cols-1 gap-4 @[480px]/params:grid-cols-2">{children}</div>
  );
}

/** P12.2 TR10e: "Trigger activity" — the registered trigger's own report, shown
 *  under its params. Rendered only for a *registered* trigger: on a draft or a
 *  deactivated flow there is nothing true to say, and saying nothing beats a
 *  row of zeroes that reads like "it fired zero times". */
function TriggerActivity({ health }: { health: TriggerHealth }) {
  const badge = healthBadge(health);
  return (
    <section className="flex flex-col gap-2">
      <hr className="border-line" />
      <h3 className="text-sm font-[650] text-ink-2">Trigger activity</h3>
      <p className="flex items-center gap-2 text-sm text-ink">
        <span aria-hidden className={cn('size-2 shrink-0 rounded-full', TONE_DOT[badge.tone])} />
        <span className="font-[650]">{badge.label}</span>
      </p>
      <p className="text-sm text-ink-2">{badge.tooltip}</p>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
        <dt className="text-ink-3">Runs started</dt>
        <dd className="text-ink-2">{health.fired_count}</dd>
        {health.filtered_count > 0 && (
          <>
            <dt className="text-ink-3">Filtered out</dt>
            <dd className="text-ink-2">{health.filtered_count}</dd>
          </>
        )}
        {health.next_fire_at && (
          <>
            <dt className="text-ink-3">Next check</dt>
            <dd className="text-ink-2">{new Date(health.next_fire_at).toLocaleString()}</dd>
          </>
        )}
      </dl>
    </section>
  );
}

/**
 * How this step did, last time it ran — from the run's own record and nothing
 * else. `NodeRunState` carries a status and a duration; it does **not** carry a
 * cost, so no cost is shown. (The mock's inspector had a "$0.008" line; there
 * is no field behind it, and a made-up number in a panel people use to debug
 * money-spending steps is the worst possible invention.)
 *
 * T1.3 turned it into a chip beside the title. Three text rows under one
 * heading — display name, mono id, run line — read as a stack of metadata; a
 * chip reads as a status, which is what it is. The error keeps its own line,
 * because a message truncated into a chip is a message nobody can act on.
 */
function RunStatusChip({ state }: { state?: NodeRunState }) {
  const status = state?.status ?? 'idle';
  const label =
    status === 'running'
      ? 'Running'
      : status === 'failed'
        ? 'Failed'
        : status === 'idle'
          ? 'Not run yet'
          : 'Succeeded';
  /* Ink and a dot on an opaque pill — not the soft/ink pair the tones are
     usually drawn as. The chip now sits on the node's own category wash, and a
     soft background on a soft background is two washes fighting: on a pink node
     the running blue reads as a smudge and the idle grey disappears into it. An
     opaque pill lifts off all nine washes, and the dot carries the colour the
     background used to. */
  const ink =
    status === 'failed'
      ? 'text-danger-ink'
      : status === 'running'
        ? 'text-running-ink'
        : status === 'idle'
          ? 'text-ink-3'
          : 'text-positive-ink';
  const dot =
    status === 'failed'
      ? 'bg-danger'
      : status === 'running'
        ? 'bg-running-ink'
        : status === 'idle'
          ? 'bg-ink-3'
          : 'bg-positive-ink';
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full bg-surface px-2 py-0.5 text-xs font-semibold',
        ink,
      )}
    >
      <span className={cn('size-1.5 shrink-0 rounded-full', dot)} aria-hidden />
      {label}
      {state?.durationMs != null && status !== 'idle' && ` · ${formatElapsed(state.durationMs)}`}
    </span>
  );
}

/** T1.3 — the step's name, edited where it is read.
 *
 *  The name *is* the node id (§17.10 has no separate label), so this is the
 *  rename the canvas plumbs through `onRename`: click the title, type, Enter.
 *  Escape abandons; a name that is taken or would break `$node("…")` is
 *  refused with the reason under the box rather than accepted and repaired.
 *
 *  When `onRename` is absent — the docked placeholder, a read-only panel — the
 *  title is plain text, not a disabled control that looks broken.
 */
function StepName({
  id,
  nodeIds,
  onRename,
  disabled,
}: {
  id: string;
  nodeIds: string[];
  onRename?: (next: string) => void;
  disabled?: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(id);
  const [copied, setCopied] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  // A different step selected, or a rename landing, resets the box.
  useEffect(() => {
    setEditing(false);
    setDraft(id);
  }, [id]);

  useEffect(() => {
    if (editing) inputRef.current?.select();
  }, [editing]);

  const others = useMemo(() => new Set(nodeIds.filter((other) => other !== id)), [nodeIds, id]);
  const problem = editing ? nodeIdProblem(draft, others, id) : null;

  const commit = () => {
    const next = draft.trim();
    if (problem || next === id) {
      setEditing(false);
      setDraft(id);
      return;
    }
    onRename?.(next);
    setEditing(false);
  };

  if (!onRename || disabled) {
    return <span className="truncate text-base font-[650] text-ink">{id}</span>;
  }

  if (editing) {
    return (
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <Input
          ref={inputRef}
          aria-label="Step name"
          className="h-9 text-base font-[650]"
          value={draft}
          spellCheck={false}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              commit();
            } else if (event.key === 'Escape') {
              event.preventDefault();
              setDraft(id);
              setEditing(false);
            }
          }}
        />
        {problem && <p className="text-sm text-danger-ink">{problem}</p>}
      </div>
    );
  }

  return (
    <span className="flex min-w-0 items-center gap-1">
      <button
        type="button"
        onClick={() => setEditing(true)}
        aria-label={`Rename this step (currently ${id})`}
        className="touch-target min-w-0 truncate rounded-sm px-1 text-left text-base font-[650] text-ink hover:bg-surface-2"
      >
        {id}
      </button>
      {/* T1.3: the id used to sit under the title as a permanently visible mono
          row. It is a debugging value — worth one tap to copy, not a third
          heading line. A visible button, not a hover reveal: on a tablet a
          hover affordance does not exist. */}
      <button
        type="button"
        onClick={() => {
          void navigator.clipboard?.writeText(id);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
        aria-label="Copy this step’s id"
        className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface-2 hover:text-ink"
      >
        <Copy className="size-3.5" aria-hidden />
      </button>
      {copied && <span className="shrink-0 text-xs text-ink-3">Copied</span>}
    </span>
  );
}

export interface ParamPanelProps {
  instance: NodeInstance | null;
  manifest: NodeManifest | null;
  /** P12.2 TR10e: this node's trigger health, when it is a registered trigger. */
  health?: TriggerHealth;
  /** Flow id — lets the pill menu read a trigger's stored payload sample. */
  flowId?: string;
  /** Display names of steps feeding the selected node (for expression hints). */
  upstreamNames: string[];
  /** P10.19: upstream steps (id + name) feeding this node — the "Insert data"
   *  source for string params, and the pill-label lookup. */
  upstreamSteps?: UpstreamRef[];
  /** Last test run id, if any — the fallback data source for pills. */
  runId?: string;
  /** Draft pinned outputs (P3.4) — the preferred pill data source. */
  pinnedData?: PinnedData;
  onChange: (name: string, value: unknown) => void;
  /** P10.22: live (per-keystroke) update for text/expression params — no undo
   *  entry. Defaults to `onChange` when omitted (non-canvas callers / tests). */
  onInput?: (name: string, value: unknown) => void;
  /** P10.22: blur-time history commit for text/expression params. */
  onCommit?: () => void;
  /** Binds a manifest credential slot into `NodeInstance.credentials[type]`. */
  onCredentialChange?: (type: string, credentialId: string) => void;
  /** Partial execution (P3.4): run the flow from this step only. */
  onRunFrom?: () => void;
  runFromDisabled?: boolean;
  /** Why "Run from here" is unavailable, said out loud on the disabled button.
   *  A control that refuses without explaining is worse than no control. */
  runFromDisabledReason?: string;
  /** §17.10 per-node settings (retries, on_error, timeout) — the Advanced
   *  section's "Error handling & retries" group. Omit and the group is hidden
   *  (non-canvas callers that can't persist a settings change). */
  onSettingsChange?: (patch: Partial<NodeSettings>) => void;
  /** W4: live (per-keystroke) update for the note field — no history entry.
   *  Omit and the note group is hidden (non-canvas callers that can't persist
   *  a note). */
  onNoteInput?: (note: string | null) => void;
  /** W4: blur-time history commit for the note field (one entry per edit),
   *  same batching boundary as `onCommit`/`onParamCommit`. */
  onNoteCommit?: () => void;
  /** This step's state in the last/current run, for the header's summary line.
   *  Undefined when the step has never run. */
  runState?: NodeRunState;
  /** Duplicate / delete this step. Rendered in the header's ⋯ menu. */
  onDuplicate?: () => void;
  onDelete?: () => void;
  /** T1.3: rename the step. A step's id is its name (§17.10 has no separate
   *  label), so the canvas owns the refactor — edges, pinned data and every
   *  `$node("id")` reference move with it. Omit and the title is plain text. */
  onRename?: (nextId: string) => void;
  /** Every id in the flow, so a clash is refused in the box rather than at
   *  save time. */
  nodeIds?: string[];
  /** T1.1: close the expanded panel and go back to the workflow. The step stays
   *  selected — closing is "let me look at the canvas", not "I'm done here".
   *  Omitted for the docked placeholder, which has nothing to close. */
  onClose?: () => void;
  /** §20.3 soft freeze: a composer turn is editing this flow, so the user's own
   *  edits are held until it lands. `inert` (React 19) takes the whole body out
   *  of pointer *and* keyboard reach in one call — putting `disabled` on each
   *  control would miss the CodeMirror expression surfaces, which are not form
   *  fields, and the pill inputs, which are contentEditable. */
  readOnly?: boolean;
}

export function ParamPanel({
  instance,
  manifest,
  health,
  flowId,
  upstreamNames,
  upstreamSteps = [],
  runId,
  pinnedData,
  onChange,
  onInput,
  onCommit,
  onCredentialChange,
  onRunFrom,
  runFromDisabled,
  runFromDisabledReason,
  onSettingsChange,
  onNoteInput,
  onNoteCommit,
  runState,
  onDuplicate,
  onDelete,
  onRename,
  nodeIds = [],
  onClose,
  readOnly,
}: ParamPanelProps) {
  // Stable identity so PillInput's relabel effect fires only on an actual
  // upstream change, not on every keystroke-driven re-render. Declared before
  // the early return to keep the hook order unconditional.
  const nodeNames = useMemo(
    () => Object.fromEntries(upstreamSteps.map((step) => [step.id, step.name])),
    [upstreamSteps],
  );
  // T3.8/T3.9: the resolved contract of every upstream step, fetched once per
  // panel rather than once per field — a node with eight string params would
  // otherwise ask eight times for the same answer. Deferred until the author
  // reaches for data (`Insert data` opening, or a pill already needing a type
  // to validate against), so merely selecting a node costs nothing.
  const [wantsContracts, setWantsContracts] = useState(false);
  const needsValidation = useMemo(
    () =>
      Object.values(instance?.params ?? {}).some(
        (value) => typeof value === 'string' && value.includes('$node('),
      ),
    [instance?.params],
  );
  const contractQueries = useStepContracts(
    upstreamSteps.map((step) => ({
      flowId,
      nodeId: step.id,
      runId,
      enabled: wantsContracts || needsValidation,
    })),
  );
  const contracts = useMemo(() => {
    const byNode: Record<string, StepContract | undefined> = {};
    upstreamSteps.forEach((step, index) => {
      byNode[step.id] = contractQueries[index]?.data;
    });
    return byNode;
  }, [upstreamSteps, contractQueries]);
  const contractsLoading = contractQueries.some((query) => query.isFetching);

  // T1.5 tab state. Declared before the early return so hook order stays
  // unconditional, and reset per step: a tab is a place in *this* step's work,
  // and landing on another step's Advanced tab is disorienting.
  const [tab, setTab] = useState<PanelTabId>('configure');
  const lastNodeId = useRef(instance?.id);
  useEffect(() => {
    if (instance?.id === lastNodeId.current) return;
    lastNodeId.current = instance?.id;
    setTab('configure');
  }, [instance?.id]);
  // A run finishing with this step selected is somebody having pressed Run and
  // now wanting the result — so the panel shows it. Only on the *transition*
  // out of `running`: jumping tabs because a status happened to be "succeeded"
  // when the step was selected would move the panel out from under a reader.
  const wasRunning = useRef(runState?.status === 'running');
  useEffect(() => {
    const status = runState?.status;
    if (wasRunning.current && (status === 'succeeded' || status === 'failed')) setTab('test');
    wasRunning.current = status === 'running';
  }, [runState?.status]);
  // Swipe between tabs on a touch screen. Horizontal-dominant and past a
  // threshold, or a scroll through a long field list would change tab.
  const swipeStart = useRef<{ x: number; y: number } | null>(null);
  const onTouchStart = useCallback((event: React.TouchEvent) => {
    const touch = event.touches[0];
    swipeStart.current = touch ? { x: touch.clientX, y: touch.clientY } : null;
  }, []);
  const onTouchEnd = useCallback(
    (event: React.TouchEvent) => {
      const start = swipeStart.current;
      const touch = event.changedTouches[0];
      swipeStart.current = null;
      if (!start || !touch) return;
      const dx = touch.clientX - start.x;
      const dy = touch.clientY - start.y;
      if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      setTab((current) => {
        const order = TABS.map((entry) => entry.id);
        const next = order.indexOf(current) + (dx < 0 ? 1 : -1);
        return order[next] ?? current;
      });
    },
    [],
  );

  // CN3 Run Code: declared before the early return so hook order stays
  // unconditional. Inert for every node but the Code node — it only calls the
  // endpoint when `run` fires.
  const codeRun = useCodeRun(flowId, instance?.id ?? '', instance?.params ?? {});
  // T3.10's AI half, same shape and same reason: inert until `infer` fires.
  const schemaInfer = useSchemaInfer(flowId, instance?.id ?? '', instance?.params ?? {});
  // CN7 codegen. Apply writes through the ordinary param `onChange`, so an
  // applied generation is one undo entry — Cmd-Z restores the previous code.
  const applyGenerated = useCallback(
    (code: string) => onChange('code', code),
    [onChange],
  );
  // CP-C4 decision 3: after a Fix-with-AI apply, move focus to Run code — a
  // nudge to re-test, never an auto-run.
  const runButtonRef = useRef<HTMLButtonElement>(null);
  const codeGen = useCodeGen(
    flowId,
    instance?.id ?? '',
    instance?.params ?? {},
    applyGenerated,
    codeRun.result && !codeRun.result.ok ? codeRun.result : undefined,
    (mode) => {
      if (mode === 'fix') runButtonRef.current?.focus();
    },
  );
  if (!instance || !manifest) {
    return (
      <aside className="flex h-full w-full flex-col overflow-hidden rounded-lg border border-line-2 bg-surface shadow-panel items-center justify-center p-6 text-center text-sm text-ink-3">
        Select a step to configure it.
      </aside>
    );
  }

  const tile = tileFor(manifest);
  const values = instance.params;
  // P10.18: `model_profile` (+`model_tier`) render as one unified picker.
  const hasModelPicker = manifest.params.some((field) => field.name === 'model_profile');
  const hasModelTier =
    hasModelPicker && manifest.params.some((field) => field.name === 'model_tier');
  // P14: the Load Asset node's `asset_id` param renders as a library picker.
  const isLoadAsset = manifest.name === 'tamtree.load_asset';
  // CN2: the Code node's `input_data` collection renders as key/value rows.
  const isCodeNode = manifest.name === 'tamtree.code';
  // T3.7: only a webhook trigger can catch a test delivery — it is the one
  // step whose output nothing else in the system can know (no manifest can
  // declare it, no inference can guess it, and there is no run until the flow
  // is published and something fires it).
  const isWebhookTrigger = manifest.name === 'tamtree.webhook_trigger';
  // P2.2: the RAG node's `alpha` renders as the shared Keywords ↔ Meaning
  // slider. Keyed on the node as well as the field name because `alpha` is a
  // common enough parameter name that a future node could mean something else
  // by it; widening this to the next node that means the same thing is one
  // membership test.
  const isKnowledgeSearch = manifest.name === 'tamtree.knowledge_search';
  // P9.1/P9.3: a KB-bound step names the base it is bound to, in words, above
  // its fields. An id in a dropdown is not an answer to "which knowledge base
  // is this filling?", and indexing into the wrong one is expensive to notice
  // and expensive to undo. Membership comes from the one list (D-K17), not from
  // a name test here, so a step cannot be KB-bound on the canvas and not in the
  // inspector.
  const isKnowledgeBoundNode = isKnowledgeBound(manifest.name);
  const visible = manifest.params
    .filter((field) => isFieldVisible(field, values, manifest.params))
    .filter((field) => !(hasModelTier && field.name === 'model_tier'));
  // Conditional visibility runs first and is untouched (`isFieldVisible`); the
  // split is applied to what survives it, so a field that isn't shown at all
  // can't land in a section and leave it looking half-empty.
  const { setup, advanced } = groupParams(visible);
  const setupRows = orderSetup(setup);
  // Advanced is not re-sorted — nothing in it is required, so "required first"
  // has nothing to say there — but it pairs its short controls the same way.
  const advancedRows = orderSetup(advanced);
  const slots = manifest.credentials ?? [];
  // Node-level settings and the note field both render inside Advanced, so
  // Advanced exists whenever either can be edited even if every param
  // happened to bucket into Setup.
  const hasAdvanced = advanced.length > 0 || Boolean(onSettingsChange) || Boolean(onNoteInput);
  // A tab with nothing behind it is not offered, and a tab that disappears
  // (the node changed, a `display_options` field went away) falls back rather
  // than leaving the body blank.
  const activeTab: PanelTabId = tab === 'advanced' && !hasAdvanced ? 'configure' : tab;

  /* One renderer, used by both sections — the field-type special cases (model
     picker, code editor, asset picker, …) are unchanged and simply render
     inside whichever section their field bucketed into. */
  const renderField = (field: ParamField) =>

            hasModelPicker && field.name === 'model_profile' ? (
              <ModelPickerRow
                key={`${instance.id}:${field.name}`}
                field={field}
                profileValue={values.model_profile ?? ''}
                tierValue={values.model_tier ?? ''}
                hasTier={hasModelTier}
                onChange={onChange}
              />
            ) : isKnowledgeSearch && field.name === 'filters' ? (
              <FiltersRow
                key={`${instance.id}:${field.name}`}
                field={field}
                kbId={typeof values.kb_id === 'string' ? values.kb_id : null}
                value={values.filters ?? field.default ?? null}
                onChange={onChange}
              />
            ) : isKnowledgeSearch && field.name === 'alpha' ? (
              <AlphaSliderRow
                key={`${instance.id}:${field.name}`}
                field={field}
                value={values.alpha ?? field.default ?? null}
                onInput={(value) => (onInput ?? onChange)('alpha', value)}
                onCommit={() => onCommit?.()}
              />
            ) : isLoadAsset && field.name === 'asset_id' ? (
              <AssetPickerRow
                key={`${instance.id}:${field.name}`}
                field={field}
                value={values.asset_id ?? ''}
                onChange={onChange}
              />
            ) : isCodeNode && field.name === 'network_hosts' ? null : isCodeNode && // rendered inside the network section
              field.name === 'network' ? (
              <NetworkControl
                key={`${instance.id}:${field.name}`}
                field={field}
                level={typeof values.network === 'string' ? values.network : 'off'}
                hosts={values.network_hosts}
                onChange={onChange}
              />
            ) : isCodeNode && field.name === 'packages' ? (
              <PackagesControl
                key={`${instance.id}:${field.name}`}
                field={field}
                value={values.packages}
                language={values.language === 'javascript' ? 'javascript' : 'python'}
                flowId={flowId}
                nodeId={instance.id}
                onChange={(next) => onChange('packages', next)}
              />
            ) : SCHEMA_PARAMS.has(field.name) && field.type === 'json' ? (
              // T3.4/T3.10: the params whose payoff is entirely downstream —
              // what a trigger sends, and what a Code node produces — are what
              // let every later step offer real fields before anything runs.
              // The control for them used to be a textarea you hand-wrote JSON
              // Schema into, which is why almost nobody filled one in.
              <SchemaBuilder
                key={`${instance.id}:${field.name}`}
                label={field.label}
                description={field.description}
                required={field.required}
                value={values[field.name] ?? field.default ?? null}
                onChange={(next) => onChange(field.name, next)}
              />
            ) : keyValueParam(manifest.name, field.name) ? (
              // T3.13/T3.14: a name→value param renders as rows whose value
              // control is the same `ExpressionModeField` a string param gets
              // — ƒx, Insert data, typed pills. It used to be a raw JSON
              // textarea, which is why "Insert data" was missing from Set
              // Fields, an HTTP body and a Code step's inputs: the promise of
              // T3.8 reached exactly one control path and these were not it.
              <div
                key={`${instance.id}:${field.name}`}
                // Text inside the rows updates the draft per keystroke and
                // records one undo entry here on blur — the P10.22 boundary
                // every other text control in the panel keeps.
                onBlur={onCommit}
              >
                <KeyValueEditor
                  {...keyValueParam(manifest.name, field.name)!}
                  label={field.label}
                  description={field.description}
                  required={field.required}
                  value={values[field.name] ?? field.default ?? null}
                  onChange={(next) => (onInput ?? onChange)(field.name, next)}
                  nodeNames={nodeNames}
                  upstreamSteps={upstreamSteps}
                  upstreamNames={upstreamNames}
                  contracts={contracts}
                  contractsLoading={contractsLoading}
                  onWantContracts={() => setWantsContracts(true)}
                />
              </div>
            ) : (
              <FieldRow
                key={`${instance.id}:${field.name}`} /* reset field-local state per node */
                field={field}
                value={values[field.name] ?? field.default ?? null}
                upstreamNames={upstreamNames}
                nodeNames={nodeNames}
                upstreamSteps={upstreamSteps}
                runId={runId}
                flowId={flowId}
                pinnedData={pinnedData}
                contracts={contracts}
                contractsLoading={contractsLoading}
                onWantContracts={() => setWantsContracts(true)}
                codeLanguage={values.language === 'javascript' ? 'javascript' : 'python'}
                codeOnRun={isCodeNode ? codeRun.run : undefined}
                codeOnGenerate={
                  isCodeNode && !codeGen.disabled ? () => codeGen.start('write') : undefined
                }
                onChange={(value) =>
                  (COMMITS_ON_CHANGE.has(field.type) ? onChange : (onInput ?? onChange))(
                    field.name,
                    value,
                  )
                }
                onCommit={onCommit}
              />
            );

  return (
    <aside className="flex h-full w-full flex-col overflow-hidden rounded-lg border border-line-2 bg-surface shadow-panel">
      {/* Header: what this step is, which one it is, how it last did — and what
          you can do to it, in two bands on one ground: the step's own category
          colour. The verbs belong to the step as much as the name does, so the
          colour that says *which* step runs under them too — and the white
          buttons read as objects on that ground rather than as a second
          surface stacked on the first. */}
      <header className="border-b border-line" style={{ background: tile.soft }}>
        {/* The whole header wears the step's category colour — the same
            `tile.soft` its canvas tile is drawn in. It answers "which step am I
            configuring?" before the name is read, which on a workflow of a
            dozen steps is the question the panel is opened with. It also
            retires the category *badge* that used to sit under the name: the
            wash says the same thing, and a badge in the category's colours on a
            ground of those colours is a label of itself. */}
        <div className="flex items-center gap-3 px-4 py-3">
          {/* The tile inverts here: white ground, category ink. On the canvas
              the wash *is* the tile against a neutral page; in this band the
              page is the wash, so a wash-on-wash tile would dissolve into it.

              The edge is the category ink dialled well back — the same
              `color-mix` at the same 30% that `TamtreeNode` gives its resting
              tile, so the two are the same object drawn on two grounds. It is
              doing more work here than there: white on a pale wash is a low
              enough contrast step that without it the tile's corners go soft
              and the shape stops being a tile at all. */}
          <span
            className="flex shrink-0 items-center justify-center border border-solid bg-surface"
            style={{
              width: PANEL_TILE_SIZE,
              height: PANEL_TILE_SIZE,
              borderRadius: PANEL_TILE_RADIUS,
              color: tile.ink,
              borderColor: `color-mix(in srgb, ${tile.ink} 30%, transparent)`,
            }}
            aria-hidden
          >
            <NodeIcon type={manifest.name} manifest={manifest} size={PANEL_TILE_ICON_SIZE} />
          </span>
          {/* T1.3: the step's own name leads, because that is what the canvas
              says and what an expression references; the node *type* is the
              second line, where it belongs — you chose it once and it never
              changes. It carries the type's description beside it, which is the
              one place in the editor that sentence earns the room: you are
              looking at this step's settings and may not know what it does.
              `text-ink-2`, not `-3`: the ground is tinted now, and the muted
              step was measured against a neutral one. */}
          <div className="min-w-0 flex-1">
            <StepName id={instance.id} nodeIds={nodeIds} onRename={onRename} disabled={readOnly} />
            <p
              className="truncate text-sm text-ink-2"
              /* The panel is narrow enough that a description of any length
                 truncates; the whole sentence is worth keeping reachable. */
              title={`${manifest.display_name}${manifest.description ? ` · ${manifest.description}` : ''}`}
            >
              {manifest.display_name}
              {manifest.description ? ` · ${manifest.description}` : ''}
            </p>
            {runState?.error && (
              <p className="mt-1 truncate text-xs font-medium text-danger-ink">{runState.error}</p>
            )}
          </div>
          {/* How it last did, at the end of the band — the one fact up here that
              changes on its own, so it gets the far side rather than a slot in
              the title's own line. */}
          <RunStatusChip state={runState} />
          {/* T1.1: the way out of the panel, in the corner every panel's way out
              is looked for, and in the same place whatever else the header is
              showing. A visible button, not a gesture and not a hover reveal —
              the step stays selected, so the canvas still says which one this
              was. `self-start` rather than centred with the rest: the corner is
              the point, and the band is two lines tall.

              Borderless, unlike the verbs below it. Those three are a row of
              peers and read as one control group, which is what the boxes are
              for; a boxed ✕ floating alone in a corner reads as a fourth member
              of a group it is not in. The glyph is enough — a ✕ in the corner
              of a panel needs no affordance explaining what it is.

              Pulled out of the band's padding with negative margins so the
              glyph sits *in* the corner rather than one gutter in from it. The
              34px hit area stays wholly inside the card; only the box's own
              slack is spent. */}
          {onClose && (
            <Button
              variant="icon"
              onClick={onClose}
              aria-label="Close the step panel"
              className="-mr-2 -mt-2 shrink-0 self-start pointer-coarse:size-11 pointer-coarse:-mr-1"
              icon={<X className="size-[18px]" aria-hidden />}
            />
          )}
        </div>

        {/* What you can do to it. T1.2 moved the run up from the footer: it is
            the panel's "test step" and belongs where the eye starts. Duplicate
            and Delete are buttons rather than the ⋯ menu they were — two taps
            to reach a two-item menu is worse than two buttons, and the canvas's
            undo covers both. Close is not here: it belongs to the panel, not to
            the step, so it keeps the corner above rather than queueing behind
            two verbs that act on something else. */}
        <div className="flex items-center gap-1.5 px-4 py-3">
          {onRunFrom && (
            <Button
              variant="primary"
              icon={<Play className="size-3.5 fill-current" aria-hidden />}
              onClick={onRunFrom}
              disabled={runFromDisabled || readOnly}
              /* Takes the row: at this width a primary sized to its own label
                 leaves an odd gap beside the icons, and "test this step" is the
                 one thing this row is for. */
              className="flex-1 pointer-coarse:h-11"
            >
              Run from here
            </Button>
          )}
          {onDuplicate && (
            <Button
              variant="secondary"
              onClick={onDuplicate}
              disabled={readOnly}
              aria-label="Duplicate step"
              title="Duplicate step"
              className="w-[34px] shrink-0 px-0 pointer-coarse:size-11"
              icon={<Copy className="size-[18px]" aria-hidden />}
            />
          )}
          {onDelete && (
            <Button
              /* `danger`, not `secondary`: the same bordered white box as its
                 neighbour, with the glyph in danger ink. A destructive verb
                 given a permanent slot beside two safe ones has to be
                 distinguishable before it is pressed, and colouring the glyph
                 is the quietest way the button vocabulary offers — the button
                 itself stays as loud as Duplicate, which is to say not. */
              variant="danger"
              onClick={onDelete}
              disabled={readOnly}
              aria-label="Delete step"
              title="Delete step (⌫)"
              className="w-[34px] shrink-0 px-0 pointer-coarse:size-11"
              icon={<Trash2 className="size-[18px]" aria-hidden />}
            />
          )}
        </div>

        {/* Why the run is refused, in the header rather than in a `title=`. A
            tooltip does not exist on a tablet, which is where this panel also
            has to work — and a control that refuses without explaining is worse
            than no control. */}
        {onRunFrom && runFromDisabled && (
          <p className="mx-4 mb-3 rounded-btn bg-warn-soft px-3 py-2 text-sm text-warn-ink">
            {runFromDisabledReason ??
              'Earlier steps need pinned outputs before this step can run on its own'}
          </p>
        )}
      </header>

      {readOnly && (
        <p className="border-b border-line bg-surface-2 px-4 py-2 text-sm text-ink-3">
          The Composer is editing this flow — your changes are paused.
        </p>
      )}

      {/* T1.5: three task-shaped tabs, in the order the work happens —
          Configure what the step does, Test it, and Advanced for the settings
          most steps never touch. Zapier collapsed four tabs into three for
          this reason; the single long scroll it replaces put the run output
          below eight fields, so the loop "change a field, run, look" scrolled
          the panel twice per iteration.

          Rendered as one tab at a time rather than CSS-hidden: the panel body
          is a scroll container, and keeping three of them mounted would make
          the scrollbar report the tallest tab's height on every tab. The
          Configure tab's own field state lives in the draft, not in the DOM,
          so nothing is lost across a switch. */}
      <div
        role="tablist"
        aria-label="Step panel sections"
        className="flex shrink-0 items-center gap-1 border-b border-line px-4"
      >
        {TABS.filter((entry) => entry.id !== 'advanced' || hasAdvanced).map((tab) => (
          <PanelTab
            key={tab.id}
            id={tab.id}
            label={tab.label}
            icon={tab.icon}
            active={activeTab === tab.id}
            onSelect={() => setTab(tab.id)}
          />
        ))}
      </div>

      {/* T1.1: the panel is now as wide as the editor, so the body is a
          measured column inside it rather than fields stretched to 1800px. The
          cap is the reading width, not the panel's — a text input the width of
          a monitor is worse than the 320px one this replaced. */}
      <div
        inert={readOnly || undefined}
        role="tabpanel"
        id={`step-panel-${activeTab}`}
        aria-labelledby={`step-tab-${activeTab}`}
        // Swipe between tabs on a coarse pointer (phase 1's "feel" line). Only
        // a dominantly horizontal gesture counts, and only past a threshold —
        // a panel that changed tab while somebody scrolled a long field list
        // would be worse than no gesture at all.
        onTouchStart={onTouchStart}
        onTouchEnd={onTouchEnd}
        className={cn(
          // No measure cap: the panel is a column narrower than any reading
          // width worth enforcing, so the fields simply take it. The caps this
          // carried were for the expanded panel, which could be most of a
          // monitor wide.
          '@container/params flex w-full flex-1 flex-col gap-4 overflow-y-auto p-4',
          // Each row after the first opens with a rule. Without them a long
          // form is one undifferentiated column of controls — the eye has
          // nothing to count, and "where does this field end and the next
          // begin" is answered only by a gap that other gaps also use.
          '[&>*+*]:border-t [&>*+*]:border-line [&>*+*]:pt-4',
          readOnly && 'opacity-60',
        )}
      >
        {activeTab === 'configure' && (
          <>
            {slots.map((requirement) => (
              <CredentialSlotRow
                key={`${instance.id}:credential:${requirement.type}`}
                requirement={requirement}
                value={instance.credentials[requirement.type] ?? null}
                onChange={(credentialId) => onCredentialChange?.(requirement.type, credentialId)}
              />
            ))}
            {slots.length > 0 && visible.length > 0 && <hr className="border-line" />}
            {isKnowledgeBoundNode && (
              <KnowledgeTargetNotice
                nodeType={manifest.name}
                kbId={typeof values.kb_id === 'string' && values.kb_id ? values.kb_id : null}
              />
            )}
            {/* "Nothing to configure" only when that is actually true. A node
                with no params of its own still has retries and a timeout, so
                the empty state must not swallow the Advanced tab — it did,
                and a whole class of node lost access to its settings. */}
            {setupRows.length === 0 && slots.length === 0 ? (
              <p className="text-sm text-ink-3">
                This step has nothing to configure.
                {hasAdvanced &&
                  (onSettingsChange
                    ? ' Its retries and timeout are on the Advanced tab.'
                    : ' Its note is on the Advanced tab.')}
              </p>
            ) : (
              /* T1.4: required first, and two short controls to a row at the
                 width phase 1 gave the panel. The container query is on the
                 body, not the viewport — the panel is a dock whose width the
                 window cannot see (the same reason `DETAIL_GRID` queries its
                 own wrapper). */
              setupRows.map((row) => (
                <FieldRowGroupView key={row.map((field) => field.name).join('+')} row={row}>
                  {row.map(renderField)}
                </FieldRowGroupView>
              ))
            )}
            {isCodeNode && <CodeGenSection gen={codeGen} />}
          </>
        )}

        {activeTab === 'test' && (
          <>
            {/* The run lives in the header too (T1.2) — it is the panel's
                primary and belongs where the eye starts. Here it is the thing
                this tab is *for*, so it is repeated rather than referenced:
                "go back up there and press the other button" is not an
                instruction a tab called Test should have to give. */}
            {onRunFrom && (
              <div>
                <Button
                  variant="primary"
                  icon={<Play className="size-3.5 fill-current" aria-hidden />}
                  onClick={onRunFrom}
                  disabled={runFromDisabled || readOnly}
                  className="pointer-coarse:h-11"
                >
                  Run from here
                </Button>
              </div>
            )}
            {isWebhookTrigger && flowId && (
              <WebhookCaptureSection
                flowId={flowId}
                nodeId={instance.id}
                onUseFields={(schema) => onChange('input_schema', schema)}
              />
            )}
            <NodeOutputPreview
              nodeId={instance.id}
              runId={runId}
              state={runState}
              pinnedItems={pinnedData?.[instance.id]}
            />
            {isCodeNode && (
              <CodeRunSection
                {...codeRun}
                runButtonRef={runButtonRef}
                onFixWithAi={codeGen.disabled ? undefined : () => codeGen.start('fix')}
                onAdoptShape={(schema) => onChange('output_schema', schema)}
                schemaInfer={readOnly ? undefined : schemaInfer}
              />
            )}
            {manifest.tier === 'declarative' && (
              // H6: a declarative node's implementation is a spec, so the
              // generic runtime can run it once and show what came back — the
              // same probe the extension config form offers (H4), on the canvas.
              <DeclarativeNodeTest
                nodeType={manifest.name}
                params={values}
                credentialId={Object.values(instance.credentials)[0] ?? null}
              />
            )}
            {health && <TriggerActivity health={health} />}
          </>
        )}

        {activeTab === 'advanced' && (
          <>
            {advancedRows.length === 0 && !onSettingsChange && !onNoteInput && (
              <p className="text-sm text-ink-3">This step has nothing to fine-tune.</p>
            )}
            {advancedRows.map((row) => (
              <FieldRowGroupView key={row.map((field) => field.name).join('+')} row={row}>
                {row.map(renderField)}
              </FieldRowGroupView>
            ))}
            {onSettingsChange && (
              <div className="flex flex-col gap-3 border-t border-line pt-4">
                <h4 className="text-xs font-semibold tracking-[0.04em] text-ink-3 uppercase">
                  Error handling &amp; retries
                </h4>
                <NodeSettingsSection settings={instance.settings} onChange={onSettingsChange} />
              </div>
            )}
            {onNoteInput && (
              <div className="flex flex-col gap-1.5 border-t border-line pt-4">
                <Label htmlFor="node-note">Note</Label>
                <textarea
                  id="node-note"
                  rows={3}
                  className={cn(CONTROL_CLASS, 'leading-relaxed')}
                  placeholder="Why this step exists, what to check before changing it…"
                  value={instance.note ?? ''}
                  onChange={(event) => onNoteInput(event.target.value === '' ? null : event.target.value)}
                  onBlur={onNoteCommit}
                  disabled={readOnly}
                />
                <p className="text-sm text-ink-3">
                  Shown on the tile as a badge, never read by a run — for the next person, not the engine.
                </p>
              </div>
            )}
          </>
        )}
      </div>

      {/* No footer. It carried Run / Duplicate / Delete, and all three are in
          the header now (T1.2) — a strip pinned to the bottom of a full-height
          panel is a lot of vertical space for two verbs nobody reaches for
          twice a day. */}
    </aside>
  );
}
