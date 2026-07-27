/**
 * /widgets — WS6 widget builder (P8.5). Create an embeddable chat widget onto a
 * crew flow, tune its display config (mode/theme/greeting), set the origins
 * allowed to embed it (SEC-E4), and copy a drop-in embed snippet
 * (script/React/iframe). Config lives server-side keyed by `widget_id`, so an
 * edit here goes live everywhere the snippet is pasted — no re-paste.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { Switch } from '../components/ui/switch';
import { listFlows } from '../lib/flows';
import { cn } from '../lib/utils';
import {
  createWidget,
  deleteWidget,
  embedSnippet,
  listWidgets,
  updateWidget,
  widgetHostOrigin,
  type EmbedVariant,
  type Widget,
  type WidgetDisplayConfig,
} from '../lib/widgets';

const MODES: { value: NonNullable<WidgetDisplayConfig['mode']>; label: string }[] = [
  { value: 'bubble', label: 'Bubble — floating launcher' },
  { value: 'window', label: 'Window — larger docked panel' },
  { value: 'fullscreen', label: 'Fullscreen — fills the screen' },
  { value: 'inline', label: 'Inline — in the page (no launcher)' },
];

const DEFAULT_ACCENT = '#1f6f43';

interface WidgetForm {
  name: string;
  flow_id: string;
  is_active: boolean;
  rate_limit_rpm: string;
  allowed_origins: string;
  config: WidgetDisplayConfig;
}

function toForm(widget: Widget | null): WidgetForm {
  return {
    name: widget?.name ?? '',
    flow_id: widget?.flow_id ?? '',
    is_active: widget?.is_active ?? true,
    rate_limit_rpm: widget?.rate_limit_rpm != null ? String(widget.rate_limit_rpm) : '',
    allowed_origins: (widget?.allowed_origins ?? []).join('\n'),
    config: { mode: 'bubble', ...(widget?.config ?? {}) },
  };
}

/** Split the origins textarea (newline/comma separated) into a clean list. */
function parseOrigins(raw: string): string[] {
  return raw
    .split(/[\n,]/)
    .map((line) => line.trim())
    .filter((line) => line !== '');
}

export function WidgetsPage() {
  const queryClient = useQueryClient();
  const widgets = useQuery({ queryKey: ['widgets'], queryFn: listWidgets });
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const crewFlows = useMemo(
    () => (flows.data?.items ?? []).filter((flow) => flow.flow_type === 'crew'),
    [flows.data?.items],
  );

  // `editing` holds the widget being edited, 'new' for the create form, or null.
  const [editing, setEditing] = useState<Widget | 'new' | null>(null);
  const [form, setForm] = useState<WidgetForm>(() => toForm(null));

  const open = (target: Widget | 'new') => {
    setEditing(target);
    setForm(toForm(target === 'new' ? null : target));
  };
  const close = () => setEditing(null);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['widgets'] });
  };

  const body = () => ({
    name: form.name.trim(),
    allowed_origins: parseOrigins(form.allowed_origins),
    config: form.config,
    rate_limit_rpm: form.rate_limit_rpm.trim() === '' ? null : Number(form.rate_limit_rpm),
    is_active: form.is_active,
  });

  const save = useMutation({
    mutationFn: () =>
      editing && editing !== 'new'
        ? updateWidget(editing.id, body())
        : createWidget({ flow_id: form.flow_id, ...body() }),
    onSuccess: (saved) => {
      invalidate();
      setEditing(saved);
      setForm(toForm(saved));
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteWidget(id),
    onSuccess: () => {
      invalidate();
      close();
    },
  });

  const isNew = editing === 'new';
  const canSave =
    form.name.trim() !== '' && (isNew ? form.flow_id !== '' : true) && !save.isPending;

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Widgets</h1>
          <p className="mt-1 text-sm text-ink-3">
            Embed a crew as a chat widget on your website. Paste the snippet once — edits here go
            live without re-pasting.
          </p>
        </div>
        {!editing && (
          <Button onClick={() => open('new')} disabled={crewFlows.length === 0}>
            New widget
          </Button>
        )}
      </div>

      {widgets.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn&apos;t load your widgets — refresh to try again.
        </p>
      )}

      {editing ? (
        <WidgetEditor
          form={form}
          setForm={setForm}
          isNew={isNew}
          widget={editing === 'new' ? null : editing}
          crewFlows={crewFlows}
          onSave={() => save.mutate()}
          onCancel={close}
          onDelete={editing !== 'new' ? () => remove.mutate(editing.id) : undefined}
          canSave={canSave}
          saving={save.isPending}
          error={
            save.isError
              ? save.error instanceof Error
                ? save.error.message
                : 'Something went wrong.'
              : null
          }
        />
      ) : (
        <WidgetList
          widgets={widgets.data ?? []}
          loading={widgets.isLoading}
          noCrewFlows={!flows.isLoading && crewFlows.length === 0}
          onOpen={open}
        />
      )}
    </div>
  );
}

function WidgetList({
  widgets,
  loading,
  noCrewFlows,
  onOpen,
}: {
  widgets: Widget[];
  loading: boolean;
  noCrewFlows: boolean;
  onOpen: (target: Widget | 'new') => void;
}) {
  if (loading) return <p className="mt-6 text-sm text-ink-3">Loading…</p>;

  if (noCrewFlows) {
    return (
      <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
        <p className="text-sm text-ink-2">You need a crew workflow first.</p>
        <p className="mt-1 text-xs text-ink-3">
          A chat widget runs on a crew. Build a crew workflow, then come back to embed it.
        </p>
      </div>
    );
  }

  if (widgets.length === 0) {
    return (
      <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
        <p className="text-sm text-ink-2">No widgets yet.</p>
        <p className="mt-1 text-xs text-ink-3">
          Create one to embed a crew as a chat widget on your site.
        </p>
        <Button className="mt-4" variant="soft" onClick={() => onOpen('new')}>
          Create your first widget
        </Button>
      </div>
    );
  }

  return (
    <div className="mt-8 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-hairline bg-surface-2 text-ink-3">
          <tr>
            <th className="px-4 py-3 font-medium">Name</th>
            <th className="px-4 py-3 font-medium">Mode</th>
            <th className="px-4 py-3 font-medium">Origins</th>
            <th className="px-4 py-3 font-medium">Status</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody>
          {widgets.map((widget) => (
            <tr key={widget.id} className="border-b border-hairline last:border-0">
              <td className="px-4 py-3 font-medium text-ink">{widget.name}</td>
              <td className="px-4 py-3 text-ink-2">{widget.config.mode ?? 'bubble'}</td>
              <td className="px-4 py-3 text-ink-2">
                {widget.allowed_origins.includes('*')
                  ? 'Any'
                  : widget.allowed_origins.length || 'None'}
              </td>
              <td className="px-4 py-3 text-ink-2">{widget.is_active ? 'Active' : 'Paused'}</td>
              <td className="px-4 py-3 text-right">
                <Button variant="ghost" size="sm" onClick={() => onOpen(widget)}>
                  Edit &amp; embed
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function WidgetEditor({
  form,
  setForm,
  isNew,
  widget,
  crewFlows,
  onSave,
  onCancel,
  onDelete,
  canSave,
  saving,
  error,
}: {
  form: WidgetForm;
  setForm: React.Dispatch<React.SetStateAction<WidgetForm>>;
  isNew: boolean;
  widget: Widget | null;
  crewFlows: { id: string; name: string }[];
  onSave: () => void;
  onCancel: () => void;
  onDelete?: () => void;
  canSave: boolean;
  saving: boolean;
  error: string | null;
}) {
  const setConfig = (patch: Partial<WidgetDisplayConfig>) =>
    setForm((prev) => ({ ...prev, config: { ...prev.config, ...patch } }));

  return (
    <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-[1fr_360px]">
      <form
        className="rounded border border-hairline bg-surface p-5 shadow-card"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSave) onSave();
        }}
      >
        <h2 className="text-sm font-semibold text-ink">{isNew ? 'New widget' : 'Settings'}</h2>
        <div className="mt-4 grid grid-cols-2 gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-name">Name</Label>
            <Input
              id="widget-name"
              placeholder="e.g. Support chat"
              value={form.name}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-flow">Crew workflow</Label>
            {isNew ? (
              <Select
                value={form.flow_id}
                onValueChange={(value) => setForm((prev) => ({ ...prev, flow_id: value }))}
              >
                <SelectTrigger id="widget-flow">
                  <SelectValue placeholder="Choose a crew" />
                </SelectTrigger>
                <SelectContent>
                  {crewFlows.map((flow) => (
                    <SelectItem key={flow.id} value={flow.id}>
                      {flow.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : (
              <Input
                id="widget-flow"
                disabled
                value={
                  crewFlows.find((flow) => flow.id === widget?.flow_id)?.name ?? widget?.flow_id ?? ''
                }
              />
            )}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-mode">Display mode</Label>
            <Select
              value={form.config.mode ?? 'bubble'}
              onValueChange={(value) => setConfig({ mode: value as WidgetDisplayConfig['mode'] })}
            >
              <SelectTrigger id="widget-mode">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {MODES.map((mode) => (
                  <SelectItem key={mode.value} value={mode.value}>
                    {mode.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-accent">Accent color</Label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                aria-label="Accent color swatch"
                className="h-9 w-10 shrink-0 cursor-pointer rounded border border-hairline-2 bg-surface"
                value={form.config.accent ?? DEFAULT_ACCENT}
                onChange={(event) => setConfig({ accent: event.target.value })}
              />
              <Input
                id="widget-accent"
                placeholder={DEFAULT_ACCENT}
                value={form.config.accent ?? ''}
                onChange={(event) => setConfig({ accent: event.target.value })}
              />
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-title">Header title</Label>
            <Input
              id="widget-title"
              placeholder={form.name || 'Widget name'}
              value={form.config.title ?? ''}
              onChange={(event) => setConfig({ title: event.target.value })}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-placeholder">Composer placeholder</Label>
            <Input
              id="widget-placeholder"
              placeholder="Type a message…"
              value={form.config.placeholder ?? ''}
              onChange={(event) => setConfig({ placeholder: event.target.value })}
            />
          </div>
          <div className="col-span-2 flex flex-col gap-1.5">
            <Label htmlFor="widget-greeting">Greeting</Label>
            <textarea
              id="widget-greeting"
              rows={2}
              placeholder="Shown when the chat opens, e.g. “Hi! How can I help?”"
              value={form.config.greeting ?? ''}
              onChange={(event) => setConfig({ greeting: event.target.value })}
              className={cn(
                'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
              )}
            />
          </div>
          <div className="col-span-2 flex flex-col gap-1.5">
            <Label htmlFor="widget-origins">Allowed origins</Label>
            <textarea
              id="widget-origins"
              rows={3}
              placeholder={'https://example.com\nhttps://app.example.com\nor * to allow any'}
              value={form.allowed_origins}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, allowed_origins: event.target.value }))
              }
              className={cn(
                'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] font-mono text-[12px] text-ink',
                'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
              )}
            />
            <p className="text-[12px] text-ink-3">
              One per line. Only these sites can embed the widget. Leave empty (or use{' '}
              <code>*</code>) to allow any.
            </p>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="widget-rate">Rate limit (per visitor / min)</Label>
            <Input
              id="widget-rate"
              type="number"
              min={1}
              placeholder="Default"
              value={form.rate_limit_rpm}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, rate_limit_rpm: event.target.value }))
              }
            />
          </div>
          <div className="flex items-end gap-2 pb-1.5">
            <Switch
              id="widget-active"
              checked={form.is_active}
              onCheckedChange={(checked) => setForm((prev) => ({ ...prev, is_active: checked }))}
            />
            <Label htmlFor="widget-active" className="cursor-pointer">
              Active
            </Label>
          </div>
        </div>

        {error && <p className="mt-3 text-sm text-critical-ink">{error}</p>}

        <div className="mt-5 flex items-center justify-between">
          <div>
            {onDelete && (
              <Button type="button" variant="danger" size="sm" onClick={onDelete}>
                Delete
              </Button>
            )}
          </div>
          <div className="flex gap-2">
            <Button type="button" variant="ghost" onClick={onCancel}>
              {isNew ? 'Cancel' : 'Back'}
            </Button>
            <Button type="submit" disabled={!canSave}>
              {saving ? 'Saving…' : isNew ? 'Create widget' : 'Save changes'}
            </Button>
          </div>
        </div>
      </form>

      <div className="flex flex-col gap-6">
        <WidgetPreview form={form} />
        {widget ? (
          <EmbedPanel widget={widget} form={form} />
        ) : (
          <div className="rounded border border-dashed border-hairline-2 bg-surface p-5 text-center text-[12px] text-ink-3">
            Create the widget to get its embed snippet.
          </div>
        )}
      </div>
    </div>
  );
}

/** A lightweight mock of the launcher/panel — not the real bundle, just enough
 *  to preview the accent/title/greeting the builder controls. */
function WidgetPreview({ form }: { form: WidgetForm }) {
  const accent = form.config.accent || DEFAULT_ACCENT;
  const title = form.config.title || form.name || 'Chat';
  const greeting = form.config.greeting || 'Hi! How can I help?';
  return (
    <div className="rounded border border-hairline bg-surface p-5 shadow-card">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-3">Preview</p>
      <div className="mt-3 overflow-hidden rounded-[10px] border border-hairline">
        <div className="px-4 py-3 text-sm font-semibold text-white" style={{ background: accent }}>
          {title}
        </div>
        <div className="bg-surface-2 px-4 py-5">
          <div className="max-w-[80%] rounded-[10px] bg-surface px-3 py-2 text-[13px] text-ink shadow-sm">
            {greeting}
          </div>
        </div>
        <div className="flex items-center gap-2 border-t border-hairline px-3 py-2">
          <div className="flex-1 rounded-full bg-surface-2 px-3 py-1.5 text-[12px] text-ink-3">
            {form.config.placeholder || 'Type a message…'}
          </div>
          <div
            className="flex size-7 items-center justify-center rounded-full text-white"
            style={{ background: accent }}
            aria-hidden
          >
            →
          </div>
        </div>
      </div>
    </div>
  );
}

const VARIANTS: { value: EmbedVariant; label: string }[] = [
  { value: 'script', label: 'Script' },
  { value: 'react', label: 'React' },
  { value: 'iframe', label: 'iframe' },
];

function EmbedPanel({ widget, form }: { widget: Widget; form: WidgetForm }) {
  const [variant, setVariant] = useState<EmbedVariant>('script');
  const [copied, setCopied] = useState(false);
  const origin = widgetHostOrigin();
  const snippet = embedSnippet(variant, widget.id, origin);

  const copy = () => {
    void navigator.clipboard?.writeText(snippet).then(
      () => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      },
      () => setCopied(false),
    );
  };

  const originsSet = parseOrigins(form.allowed_origins);
  const iframeNeedsHost =
    variant === 'iframe' && !originsSet.includes('*') && !originsSet.includes(origin);

  return (
    <div className="rounded border border-hairline bg-surface p-5 shadow-card">
      <div className="flex items-center justify-between">
        <p className="text-sm font-semibold text-ink">Embed snippet</p>
        <Button variant="ghost" size="sm" onClick={copy}>
          {copied ? 'Copied' : 'Copy'}
        </Button>
      </div>
      <div className="mt-3 inline-flex rounded-[8px] border border-hairline-2 p-0.5">
        {VARIANTS.map((option) => (
          <button
            key={option.value}
            type="button"
            onClick={() => setVariant(option.value)}
            className={cn(
              'rounded-[6px] px-2.5 py-1 text-[12px] font-medium',
              variant === option.value ? 'bg-brand-soft text-brand-ink' : 'text-ink-3',
            )}
          >
            {option.label}
          </button>
        ))}
      </div>
      <pre className="mt-3 overflow-x-auto rounded-[8px] bg-surface-2 p-3 text-[11.5px] leading-relaxed text-ink">
        <code>{snippet}</code>
      </pre>
      {variant === 'iframe' && iframeNeedsHost && (
        <p className="mt-2 text-[12px] text-ink-3">
          The iframe is served from <code>{origin}</code> — add that origin (or <code>*</code>) to
          Allowed origins so it can connect.
        </p>
      )}
      {!widget.is_active && (
        <p className="mt-2 text-[12px] text-critical-ink">
          This widget is paused — visitors can&apos;t connect until it&apos;s active.
        </p>
      )}
    </div>
  );
}
