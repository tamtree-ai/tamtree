/**
 * The Add/Edit shape, built from `components/ui` — one field of every kind the
 * library has, in the detail-page frame, with the states a form actually has.
 *
 * Two things this page is here to prove, neither of which the catalogue can:
 *
 * 1. **The shared frame constants hold.** It imports `DETAIL_PAGE_FRAME_STICKY`,
 *    `DETAIL_PAGE_WRAPPER`, `DETAIL_GRID`, `DETAIL_COLUMN` and
 *    `DETAIL_RAIL_SCROLLING` rather than re-typing them — and it is
 *    `DETAIL_COLUMN`'s first consumer anywhere in the app. Every detail page so
 *    far declared private copies instead, which is how four copies of the grid
 *    string ended up in the tree. It is also `DETAIL_GRID`'s first consumer:
 *    the grid used to be an inline style, which is why it had no responsive
 *    collapse and why forking it was the only way to want one. Narrow the
 *    window and the columns stack now.
 * 2. **The gaps it found are closed.** This page was built to make the missing
 *    primitives visible as gaps, and it did: there was no `Textarea`, no
 *    `Field`/`Hint`, no `Checkbox`, and no container for `Choice`, so the
 *    textarea wore the exported `fieldClass` string, the checkbox was a raw
 *    `<input>` with `accent-[var(--brand)]`, and the radio set was a
 *    hand-rolled `<fieldset>` with no arrow keys. All four exist now, and this
 *    page composes them — so it is also the proof that they compose.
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

import { Activity, AlertTriangle, ChevronLeft, ClipboardList, Copy, Cpu, MoreHorizontal, ShieldCheck, SquarePen, Trash2, Wrench } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';

import {
  Badge,
  Button,
  buttonClass,
  Checkbox,
  Combobox,
  ConfirmDialog,
  DETAIL_COLUMN,
  DETAIL_GRID,
  DETAIL_PAGE_FRAME_STICKY,
  DETAIL_PAGE_WRAPPER,
  DETAIL_RAIL_SCROLLING,
  Disclosure,
  Field,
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
  RadioGroup,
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
  SwitchRow,
  TagInput,
  Textarea,
  Timeline,
  TimelineItem,
  useToast,
} from '../../../components/ui';
import { useLeaveGuard, usePageHeader } from '../../../layouts/AppShell';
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

  // One guard, two exits: the shell's own back link (through `useLeaveGuard`)
  // and the hero's, which is an ordinary `<Link>` the context never sees.
  const guardLeave = dirty
    ? (event: React.MouseEvent) => {
        if (!window.confirm('Discard unsaved changes?')) event.preventDefault();
      }
    : null;

  useLeaveGuard(guardLeave);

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
          Every control below is a library primitive. The three that used to be marked{' '}
          <strong>gap</strong> — the textarea, the checkbox, the radio group — are{' '}
          <code className="font-mono text-xs">Textarea</code>,{' '}
          <code className="font-mono text-xs">Checkbox</code> and{' '}
          <code className="font-mono text-xs">RadioGroup</code> now, and the label/hint
          stack around each of them is <code className="font-mono text-xs">Field</code>.
          Nothing on this page hand-rolls a recipe, which is the only honest test of
          whether the library is finished.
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
          <div className={DETAIL_GRID}>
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
              {/* Back sits *in* the title line rather than above it, where the
                  `back` prop would put it: the hero is sticky, and a link in
                  the fold would be gone by the time you wanted it. An anchor,
                  not a button — it navigates, so middle-click and
                  open-in-new-tab have to work (see `buttonClass`). */}
              <Link
                to="/foundations/list"
                onClick={guardLeave ?? undefined}
                aria-label="Back to records"
                className={buttonClass({ variant: 'icon' }, '-ml-1.5 shrink-0')}
              >
                <ChevronLeft className="h-[18px] w-[18px]" aria-hidden />
              </Link>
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

        <div className={DETAIL_GRID}>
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
                  {/* `Field` owns the label, the hint, the error and the
                      wiring between them — the error replaces the hint rather
                      than stacking under it, and drives `aria-invalid` on the
                      control from the same prop that draws the message. */}
                  <Field
                    htmlFor="f-name"
                    label="Name"
                    hint="Shown wherever this record appears."
                    error={nameError}
                  >
                    {(field) => (
                      <Input
                        {...field}
                        value={form.name}
                        placeholder="e.g. Refund assessor"
                        onChange={(e) => set('name', e.target.value)}
                      />
                    )}
                  </Field>

                  <Field
                    htmlFor="f-key"
                    label="Reference key"
                    hint="Used in logs and API calls. Cannot be changed later."
                    error={keyError}
                  >
                    {(field) => (
                      <Input
                        {...field}
                        className="font-mono"
                        value={form.key}
                        placeholder="refund-assessor"
                        onChange={(e) => set('key', e.target.value)}
                      />
                    )}
                  </Field>
                </div>

                <Field
                  htmlFor="f-description"
                  label="Description"
                  hint="Shown under the title and in the listing card."
                >
                  {(field) => (
                    <Input
                      {...field}
                      value={form.description}
                      placeholder="One sentence on what it does."
                      onChange={(e) => set('description', e.target.value)}
                    />
                  )}
                </Field>

                <Field
                  htmlFor="f-instructions"
                  label="Instructions"
                  hint="Read before every reply. Long is fine; vague is not."
                >
                  {(field) => (
                    <Textarea
                      {...field}
                      rows={6}
                      value={form.instructions}
                      placeholder="Write it like you'd brief a new teammate."
                      onChange={(e) => set('instructions', e.target.value)}
                    />
                  )}
                </Field>

                {/* A composite control: the id belongs on the input `TagInput`
                    renders, not on a wrapper, so this is the plain-children
                    form of `Field` and the wiring stays with the caller. */}
                <Field
                  htmlFor="f-tags"
                  label="Tags"
                  hint="Used for filtering in the listing. Enter to add."
                >
                  <TagInput
                    id="f-tags"
                    value={form.tags}
                    onChange={(tags) => set('tags', tags)}
                    placeholder="Add a tag…"
                  />
                </Field>
              </div>
            </Section>

            <Section
              density="page"
              icon={Cpu}
              title="Model and runtime"
              description="Which model answers, and how much work it is allowed to do before it has to reply."
            >
              <div className="flex flex-col gap-4 p-5">
                {/* `Select` is composite — its id belongs on `SelectTrigger`,
                    so this is `Field`'s plain-children form too. */}
                <Field
                  htmlFor="f-model"
                  label="Model"
                  hint="Falls back to the workspace default if this one is unavailable."
                >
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
                </Field>

                <Field
                  htmlFor="f-region"
                  label="Region"
                  hint="Type to filter, or enter a region this list does not know about."
                >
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
                </Field>

                {/* One tab stop, arrow keys between the options — the part a
                    hand-rolled `<fieldset>` of `Choice`s cannot give you. */}
                <RadioGroup
                  legend="Effort"
                  hint="Applies to every run. Cost scales with it."
                  value={form.runtime}
                  onChange={(value) => set('runtime', value)}
                  options={RUNTIMES}
                />

                <Field
                  htmlFor="f-steps"
                  label="Max tool steps"
                  hint="It stops and replies with what it has once it hits this."
                >
                  {(field) => (
                    <Input
                      {...field}
                      type="number"
                      min={1}
                      max={40}
                      className="max-w-32"
                      value={form.maxSteps}
                      onChange={(e) => set('maxSteps', e.target.value)}
                    />
                  )}
                </Field>
              </div>
            </Section>

            <Section
              density="page"
              icon={ShieldCheck}
              title="Guardrails"
              description="What it may do without asking, and what it has to leave for a person."
            >
              <div className="flex flex-col gap-4 p-5">
                {/* Sentence case at body size, not the 11px micro-label: this
                    row's name is the thing being switched, not a caption for
                    the control that switches it. */}
                <SwitchRow
                  id="f-auto"
                  label="Auto-approve refunds under $50"
                  description="Anything above always waits for a person, whatever this says."
                  checked={form.autoApprove}
                  onCheckedChange={(checked) => set('autoApprove', checked)}
                />

                <SwitchRow
                  id="f-logs"
                  label="Log full request payloads"
                  description="Useful for debugging. Off in workspaces handling personal data."
                  checked={form.logPayloads}
                  onCheckedChange={(checked) => set('logPayloads', checked)}
                />

                <Checkbox
                  label="I understand this record can act on live customer data."
                  description="Runs against production orders, refunds and customer records."
                  checked={form.acknowledged}
                  onChange={(e) => set('acknowledged', e.target.checked)}
                />
              </div>
            </Section>

            <Disclosure
              icon={Wrench}
              title="Advanced settings"
              description="You usually don't need to touch these."
            >
              <div className="flex flex-col gap-4 p-5">
                <Field
                  htmlFor="f-timeout"
                  label="Request timeout (seconds)"
                  hint="Applies per tool call, not to the whole run."
                >
                  {(field) => <Input {...field} className="max-w-32" defaultValue="30" />}
                </Field>
                <Field
                  htmlFor="f-headers"
                  label="Extra headers"
                  hint="One per line, as `Name: value`."
                >
                  {(field) => <Textarea {...field} rows={3} className="font-mono" />}
                </Field>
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
