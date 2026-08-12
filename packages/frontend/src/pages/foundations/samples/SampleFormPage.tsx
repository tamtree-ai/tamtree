/**
 * The Add/Edit shape, built from `components/ui` — one field of every kind the
 * library has, in the detail-page frame, with the states a form actually has.
 *
 * Two things this page is here to prove, neither of which the catalogue can:
 *
 * 1. **The shared frame constants hold.** It imports `DETAIL_PAGE_FRAME_STICKY`,
 *    `DETAIL_PAGE_WRAPPER`, `DETAIL_GRID_COLUMNS`, `DETAIL_COLUMN` and
 *    `DETAIL_RAIL_SCROLLING` rather than re-typing them — and it is
 *    `DETAIL_COLUMN`'s first consumer anywhere in the app. Every detail page so
 *    far declared private copies instead, which is how four copies of the grid
 *    string ended up in the tree.
 * 2. **The gaps are visible as gaps.** There is no `Textarea`, no `Field`, no
 *    `Checkbox` primitive, so the textarea below wears the exported `fieldClass`
 *    string and the checkbox is a raw input. They are marked where they appear.
 *    Papering over them here would hide the finding this page exists to make.
 *
 * The header's action row is a `PageActions` cluster in the fixed order — named
 * secondaries, overflow `⋯`, then the primary hard against the right edge.
 * `Duplicate` was promoted out of the menu to get there: it is the one thing in
 * it a person reaches for on purpose, and a menu is where actions go to be
 * forgotten. `Delete` and `Export` stay behind the `⋯`, which is what it is for.
 *
 * The hero itself is `sticky`: title, lede and the action cluster stay put while
 * the form scrolls under them, which is the point of putting the primary up
 * there on a page this long. The rail gives up its own stickiness in exchange
 * (`DETAIL_RAIL_SCROLLING`) — see that constant for why only one of them can
 * have it.
 *
 * Which leaves the sticky bar with one job. It used to carry `Save` beside the
 * header's; two primaries on screen at once, both reading roughly "save", is one
 * too many to keep in step and one too many to look at. Now that the header's
 * cannot scroll away, the bar is the *warning* — "you have unsaved changes" —
 * plus the `Discard` that only makes sense next to it.
 *
 * Dev-only; see `foundations-dev-only.test.ts`.
 */

import { Activity, AlertTriangle, ClipboardList, Copy, Cpu, MoreHorizontal, ShieldCheck, SquarePen, Trash2, Wrench } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import {
  Badge,
  Button,
  Choice,
  Combobox,
  ConfirmDialog,
  DETAIL_COLUMN,
  DETAIL_GRID_COLUMNS,
  DETAIL_PAGE_FRAME_STICKY,
  DETAIL_PAGE_WRAPPER,
  DETAIL_RAIL_SCROLLING,
  Disclosure,
  Identifier,
  IdentityTile,
  Input,
  Label,
  Menu,
  MenuContent,
  MenuItem,
  MenuTrigger,
  MetaBar,
  Meter,
  Notice,
  PageHeader,
  RailEmpty,
  RailStat,
  RailWidget,
  Section,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Skeleton,
  StatusDot,
  StickyActionBar,
  Switch,
  TagInput,
  Timeline,
  TimelineItem,
  fieldClass,
  useToast,
} from '../../../components/ui';
import { useLeaveGuard, usePageHeader } from '../../../layouts/AppShell';
import { cn } from '../../../lib/utils';
import { Specimen, Stage, StageNote } from '../chrome';
import { SAMPLE_MODELS } from './fixtures';

type Mode = 'add' | 'edit';
type StateMode = 'ready' | 'loading' | 'error';

interface FormState {
  name: string;
  key: string;
  description: string;
  instructions: string;
  model: string;
  runtime: string;
  tags: string[];
  maxSteps: string;
  autoApprove: boolean;
  logPayloads: boolean;
  acknowledged: boolean;
}

const EMPTY: FormState = {
  name: '',
  key: '',
  description: '',
  instructions: '',
  model: SAMPLE_MODELS[1],
  runtime: 'balanced',
  tags: [],
  maxSteps: '8',
  autoApprove: false,
  logPayloads: true,
  acknowledged: false,
};

const LOADED: FormState = {
  name: 'Refund assessor',
  key: 'refund-assessor',
  description: 'Decides whether an inbound refund request qualifies under the current policy.',
  instructions:
    'You assess refund requests for an online store. Read the message, check it against the ' +
    'refund window and the condition rules, and either approve, decline with a reason, or ' +
    'escalate. Never guess at an order number.',
  model: SAMPLE_MODELS[0],
  runtime: 'thorough',
  tags: ['billing', 'support', 'tier-1'],
  maxSteps: '12',
  autoApprove: false,
  logPayloads: true,
  acknowledged: true,
};

const RUNTIMES = [
  { value: 'fast', name: 'Fast', description: 'One pass, no tool use. Cheapest, and wrong more often.' },
  { value: 'balanced', name: 'Balanced', description: 'Tools allowed, up to the step limit below. The default.' },
  { value: 'thorough', name: 'Thorough', description: 'Re-reads its own answer before replying. Roughly 3× the cost.' },
];

export function SampleFormPage() {
  const [mode, setMode] = useState<Mode>('edit');
  const [stateMode, setStateMode] = useState<StateMode>('ready');
  const [form, setForm] = useState<FormState>(LOADED);
  const [confirming, setConfirming] = useState(false);
  const { toast } = useToast();

  const baseline = mode === 'add' ? EMPTY : LOADED;
  const dirty = useMemo(
    () => JSON.stringify(form) !== JSON.stringify(baseline),
    [form, baseline],
  );

  usePageHeader({
    title: mode === 'add' ? 'New record' : 'Record details',
    icon: SquarePen,
    back: '/foundations/list',
  });

  useLeaveGuard(
    dirty
      ? (event) => {
          if (!window.confirm('Discard unsaved changes?')) event.preventDefault();
        }
      : null,
  );

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((current) => ({ ...current, [key]: value }));

  const switchMode = (next: Mode) => {
    setMode(next);
    setForm(next === 'add' ? EMPTY : LOADED);
  };

  const nameError = form.name.trim() === '' ? 'A record needs a name.' : null;
  const keyError = /[^a-z0-9-]/.test(form.key) ? 'Lower-case letters, digits and hyphens only.' : null;
  const invalid = nameError !== null || keyError !== null;

  // One function, two buttons. Two copies of this would be two things to keep
  // in step, and the one that drifts is always the one nobody clicked.
  const save = () => {
    setForm(baseline);
    toast('Saved.', 'success');
  };

  const scaffold = (
    <Stage tint className="mb-8">
      <Specimen
        title="What this page is"
        code="pages/foundations/samples/SampleFormPage.tsx"
        note="Dev only. Nothing here saves."
      >
        <p className="max-w-[70ch] text-sm leading-[1.6] text-ink-2">
          The detail/edit shape with one field of every kind the library ships, in the
          shared frame constants. Switch between <em>Add</em> and <em>Edit</em> to compare
          an empty create against a populated record, and edit anything to raise the save
          bar.
        </p>
        <StageNote>
          Three controls below are marked <strong>gap</strong>: the textarea, the checkbox
          and the radio group. The library has no primitive for any of them, so they are
          written by hand here on purpose — the point is that you can see where the
          library stops.
        </StageNote>
        <div className="mt-4 flex flex-wrap gap-4">
          <div className="flex items-center gap-2">
            <Label htmlFor="sample-mode">Mode</Label>
            <div className="flex gap-1.5" id="sample-mode">
              {(['add', 'edit'] as const).map((value) => (
                <Button
                  key={value}
                  size="sm"
                  variant={mode === value ? 'primary' : 'secondary'}
                  onClick={() => switchMode(value)}
                >
                  {value === 'add' ? 'Add' : 'Edit'}
                </Button>
              ))}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Label htmlFor="sample-state">State</Label>
            <div className="flex gap-1.5" id="sample-state">
              {(['ready', 'loading', 'error'] as const).map((value) => (
                <Button
                  key={value}
                  size="sm"
                  variant={stateMode === value ? 'primary' : 'secondary'}
                  onClick={() => setStateMode(value)}
                >
                  {value[0].toUpperCase() + value.slice(1)}
                </Button>
              ))}
            </div>
          </div>
        </div>
      </Specimen>
    </Stage>
  );

  if (stateMode === 'error') {
    return (
      <div className="p-8">
        {scaffold}
        <p className="text-sm text-danger-ink">Couldn&rsquo;t load this record.</p>
        <Button variant="ghost" className="mt-3" onClick={() => setStateMode('ready')}>
          Retry
        </Button>
      </div>
    );
  }

  if (stateMode === 'loading') {
    // The same constants as the loaded branch, so the swap cannot reflow.
    return (
      <div className={DETAIL_PAGE_FRAME_STICKY}>
        {scaffold}
        <div className={DETAIL_PAGE_WRAPPER}>
          <Skeleton className="h-9 w-72" />
          <div className="grid gap-6" style={{ gridTemplateColumns: DETAIL_GRID_COLUMNS }}>
            <div className={DETAIL_COLUMN}>
              {Array.from({ length: 4 }, (_, i) => (
                <Skeleton key={i} className="h-44 w-full" />
              ))}
            </div>
            <div className={DETAIL_RAIL_SCROLLING}>
              {Array.from({ length: 3 }, (_, i) => (
                <Skeleton key={i} className="h-32 w-full" />
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={DETAIL_PAGE_FRAME_STICKY}>
      {scaffold}

      <div className={DETAIL_PAGE_WRAPPER}>
        <PageHeader
          sticky
          eyebrow={
            <MetaBar
              items={[
                <StatusDot key="status" tone="good" label="Healthy" />,
                'v12',
                <Identifier key="id">sample-001</Identifier>,
                'Updated 2 days ago',
              ]}
            />
          }
          title={
            <span className="flex items-center gap-3">
              <IdentityTile id="sample-001" label={form.name || 'New record'} />
              {form.name || <span className="text-ink-3 italic">Untitled record</span>}
              {mode === 'edit' && <Badge tone="live">Live</Badge>}
            </span>
          }
          lede={
            form.description || (
              <span className="text-ink-3 italic">No description yet</span>
            )
          }
          actions={
            <>
              <Button
                variant="secondary"
                icon={<Activity className="h-4 w-4" aria-hidden />}
              >
                Test run
              </Button>
              <Button variant="secondary" icon={<Copy className="h-4 w-4" aria-hidden />}>
                Duplicate
              </Button>
              <Menu>
                <MenuTrigger aria-label={`More actions for ${form.name || 'this record'}`}>
                  <MoreHorizontal size={15} aria-hidden />
                </MenuTrigger>
                <MenuContent>
                  <MenuItem onSelect={() => {}}>Export</MenuItem>
                  <MenuItem
                    danger
                    icon={<Trash2 className="h-4 w-4" aria-hidden />}
                    onSelect={() => setConfirming(true)}
                  >
                    Delete
                  </MenuItem>
                </MenuContent>
              </Menu>
              {/* Disabled rather than hidden while there is nothing to save: a
                  primary that comes and goes moves every button beside it. */}
              <Button disabled={!dirty || invalid} onClick={save}>
                {mode === 'add' ? 'Create record' : 'Save changes'}
              </Button>
            </>
          }
        />

        <div className="grid gap-6" style={{ gridTemplateColumns: DETAIL_GRID_COLUMNS }}>
          <div className={DETAIL_COLUMN}>
            <Notice tone="warn" title="Two tools could not be loaded">
              The catalogue is reachable but two entries failed to resolve, so the tool
              picker below is incomplete. Everything else on this page is current.
            </Notice>

            <Section
              density="page"
              icon={ClipboardList}
              title="Identity"
              description="What this record is called, and how other things refer to it. The key is what appears in logs and API calls."
            >
              <div className="flex flex-col gap-4 p-5">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="f-name">Name</Label>
                    <Input
                      id="f-name"
                      value={form.name}
                      aria-invalid={nameError ? true : undefined}
                      aria-describedby="f-name-hint"
                      placeholder="e.g. Refund assessor"
                      onChange={(e) => set('name', e.target.value)}
                    />
                    {/* Error replaces the hint — they never stack. */}
                    <span
                      id="f-name-hint"
                      className={cn('text-xs', nameError ? 'text-danger-ink' : 'text-ink-3')}
                    >
                      {nameError ?? 'Shown wherever this record appears.'}
                    </span>
                  </div>

                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="f-key">Reference key</Label>
                    <Input
                      id="f-key"
                      className="font-mono"
                      value={form.key}
                      aria-invalid={keyError ? true : undefined}
                      aria-describedby="f-key-hint"
                      placeholder="refund-assessor"
                      onChange={(e) => set('key', e.target.value)}
                    />
                    <span
                      id="f-key-hint"
                      className={cn('text-xs', keyError ? 'text-danger-ink' : 'text-ink-3')}
                    >
                      {keyError ?? 'Used in logs and API calls. Cannot be changed later.'}
                    </span>
                  </div>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-description">Description</Label>
                  <Input
                    id="f-description"
                    value={form.description}
                    aria-describedby="f-description-hint"
                    placeholder="One sentence on what it does."
                    onChange={(e) => set('description', e.target.value)}
                  />
                  <span id="f-description-hint" className="text-xs text-ink-3">
                    Shown under the title and in the listing card.
                  </span>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-instructions">
                    Instructions{' '}
                    <span className="font-mono text-[11px] tracking-normal text-warn-ink normal-case">
                      gap: no Textarea primitive
                    </span>
                  </Label>
                  {/* The library has no `<Textarea>`; `fieldClass` is the
                      exported escape hatch, and this is what every page using
                      one is really doing. Twenty of them re-type it instead. */}
                  <textarea
                    id="f-instructions"
                    rows={6}
                    className={fieldClass}
                    value={form.instructions}
                    aria-describedby="f-instructions-hint"
                    placeholder="Write it like you'd brief a new teammate."
                    onChange={(e) => set('instructions', e.target.value)}
                  />
                  <span id="f-instructions-hint" className="text-xs text-ink-3">
                    Read before every reply. Long is fine; vague is not.
                  </span>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-tags">Tags</Label>
                  <TagInput
                    id="f-tags"
                    value={form.tags}
                    onChange={(tags) => set('tags', tags)}
                    placeholder="Add a tag…"
                  />
                  <span className="text-xs text-ink-3">
                    Used for filtering in the listing. Enter to add.
                  </span>
                </div>
              </div>
            </Section>

            <Section
              density="page"
              icon={Cpu}
              title="Model and runtime"
              description="Which model answers, and how much work it is allowed to do before it has to reply."
            >
              <div className="flex flex-col gap-4 p-5">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-model">Model</Label>
                  <Select value={form.model} onValueChange={(value) => set('model', value)}>
                    <SelectTrigger id="f-model">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {SAMPLE_MODELS.map((model) => (
                        <SelectItem key={model} value={model}>
                          {model}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <span className="text-xs text-ink-3">
                    Falls back to the workspace default if this one is unavailable.
                  </span>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-region">Region</Label>
                  <Combobox
                    id="f-region"
                    value={form.runtime === 'fast' ? 'eu-west-1' : 'us-east-1'}
                    onChange={() => {}}
                    options={[
                      { value: 'us-east-1', label: 'us-east-1', hint: 'Default' },
                      { value: 'eu-west-1', label: 'eu-west-1', hint: 'Data stays in the EU' },
                      { value: 'ap-south-1', label: 'ap-south-1' },
                    ]}
                    allowCustom
                  />
                  <span className="text-xs text-ink-3">
                    Type to filter, or enter a region this list does not know about.
                  </span>
                </div>

                <fieldset className="flex flex-col gap-1.5">
                  <legend className="mb-1.5 text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">
                    Effort{' '}
                    <span className="font-mono text-[11px] tracking-normal text-warn-ink normal-case">
                      gap: no RadioGroup — Choice is a single row
                    </span>
                  </legend>
                  {/* `Choice` is one radio-card. There is no container that
                      groups them, so the fieldset/legend is hand-rolled. */}
                  <div className="flex flex-col gap-2">
                    {RUNTIMES.map((runtime) => (
                      <Choice
                        key={runtime.value}
                        checked={form.runtime === runtime.value}
                        onSelect={() => set('runtime', runtime.value)}
                        name={runtime.name}
                        description={runtime.description}
                      />
                    ))}
                  </div>
                </fieldset>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-steps">Max tool steps</Label>
                  <Input
                    id="f-steps"
                    type="number"
                    min={1}
                    max={40}
                    className="max-w-32"
                    value={form.maxSteps}
                    onChange={(e) => set('maxSteps', e.target.value)}
                  />
                  <span className="text-xs text-ink-3">
                    It stops and replies with what it has once it hits this.
                  </span>
                </div>
              </div>
            </Section>

            <Section
              density="page"
              icon={ShieldCheck}
              title="Guardrails"
              description="What it may do without asking, and what it has to leave for a person."
            >
              <div className="flex flex-col gap-4 p-5">
                <div className="flex items-start justify-between gap-4">
                  <span className="flex flex-col gap-0.5">
                    <Label htmlFor="f-auto">Auto-approve refunds under $50</Label>
                    <span className="text-xs text-ink-3">
                      Anything above always waits for a person, whatever this says.
                    </span>
                  </span>
                  <Switch
                    id="f-auto"
                    checked={form.autoApprove}
                    onCheckedChange={(checked) => set('autoApprove', checked)}
                  />
                </div>

                <div className="flex items-start justify-between gap-4">
                  <span className="flex flex-col gap-0.5">
                    <Label htmlFor="f-logs">Log full request payloads</Label>
                    <span className="text-xs text-ink-3">
                      Useful for debugging. Off in workspaces handling personal data.
                    </span>
                  </span>
                  <Switch
                    id="f-logs"
                    checked={form.logPayloads}
                    onCheckedChange={(checked) => set('logPayloads', checked)}
                  />
                </div>

                <label className="flex items-start gap-2.5 text-sm text-ink-2">
                  {/* No `Checkbox` primitive. `fieldClass` is an input recipe
                      and does not fit a checkbox, so this is fully hand-rolled
                      — the most exposed of the three gaps. */}
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--brand)]"
                    checked={form.acknowledged}
                    onChange={(e) => set('acknowledged', e.target.checked)}
                  />
                  <span>
                    I understand this record can act on live customer data.{' '}
                    <span className="font-mono text-[11px] text-warn-ink">
                      gap: no Checkbox primitive
                    </span>
                  </span>
                </label>
              </div>
            </Section>

            <Disclosure
              icon={Wrench}
              title="Advanced settings"
              description="You usually don't need to touch these."
            >
              <div className="flex flex-col gap-4 p-5">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-timeout">Request timeout (seconds)</Label>
                  <Input id="f-timeout" className="max-w-32" defaultValue="30" />
                  <span className="text-xs text-ink-3">
                    Applies per tool call, not to the whole run.
                  </span>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="f-headers">Extra headers</Label>
                  <textarea id="f-headers" rows={3} className={cn(fieldClass, 'font-mono')} />
                  <span className="text-xs text-ink-3">One per line, as `Name: value`.</span>
                </div>
              </div>
            </Disclosure>
          </div>

          <div className={DETAIL_RAIL_SCROLLING}>
            <RailWidget icon={Activity} label="Activity" right="7 days">
              <RailStat label="Runs" value={<span className="tabular-nums">1,284</span>} />
              <RailStat label="Success" value={<span className="tabular-nums">97.2%</span>} />
              <RailStat label="Median" value={<span className="tabular-nums">2.4s</span>} />
            </RailWidget>

            <RailWidget icon={Cpu} label="Budget" right="This month">
              <div className="flex flex-col gap-3">
                <Meter value={0.91} tone="warn" label="Monthly budget used" />
                <p className="text-xs text-ink-3 tabular-nums">$455 of $500 · 91%</p>
              </div>
            </RailWidget>

            <RailWidget icon={AlertTriangle} label="Evaluations" right="30 days">
              {/* Nothing measured renders as an empty state, never as a zero —
                  a zero reads as a measurement that came back. */}
              <RailEmpty>No evaluations in the last 30 days</RailEmpty>
            </RailWidget>

            <RailWidget icon={ClipboardList} label="Recent changes" right="7 days">
              <Timeline>
                <TimelineItem tone="good" name="Published v12" time="2d ago">
                  Instructions and step limit.
                </TimelineItem>
                <TimelineItem tone="running" name="Test run" time="2d ago">
                  38 cases, 2 failures.
                </TimelineItem>
                <TimelineItem tone="danger" name="Rolled back v11" time="5d ago">
                  Escalation loop.
                </TimelineItem>
                <TimelineItem name="Created" time="Mar 4" />
              </Timeline>
            </RailWidget>
          </div>
        </div>
      </div>

      <StickyActionBar
        visible={dirty}
        left={
          <span>
            You have unsaved changes.
            {invalid && ' Fix the fields marked above before saving.'}
          </span>
        }
        actions={
          // No Save here: it is pinned in the header, four inches up and always
          // on screen. Discard has no other home.
          <Button variant="ghost" onClick={() => setForm(baseline)}>
            Discard
          </Button>
        }
      />

      <ConfirmDialog
        isOpen={confirming}
        onClose={() => setConfirming(false)}
        onConfirm={() => {
          setConfirming(false);
          toast('Nothing was deleted — this is a fixture.', 'info');
        }}
        danger
        title="Delete this record?"
        description="This cannot be undone. Anything referencing it will start failing."
        confirmLabel="Delete"
      />
    </div>
  );
}
