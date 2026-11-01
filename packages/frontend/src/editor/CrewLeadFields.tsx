/**
 * The crew lead's own controls — the ones the generic field renderer cannot
 * draw from a manifest alone (crew-lead panel review, 2026-11-01):
 *
 * - **Agent + members.** The picker says *which* agent; the line under it says
 *   what that agent brings (model, tools, built-ins), and the members list says
 *   who it can hand work to. Members live on the canvas as tiles, so this list
 *   only names them and selects the tile — it never edits a member itself.
 * - **Answer as.** Most crews answer in a paragraph, so the field builder only
 *   opens once the author asks for structured fields.
 * - **Durations and money.** A wait is stored in seconds but read in hours; a
 *   cost cap is a dollar amount.
 */

import { useQuery } from '@tanstack/react-query';
import { Users } from 'lucide-react';
import { useState } from 'react';

import {
  IconChip,
  Input,
  Row,
  RowAddButton,
  RowList,
  SegmentedTabs,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  TagList,
} from '../components/ui';
import { getAgent } from '../lib/agents';
import { cn } from '../lib/utils';
import { AgentReferenceControl } from './AgentReferenceControl';
import { memberNodeId, projectMembers } from './members-projection';
import { SchemaBuilder } from './SchemaBuilder';
import type { NodeInstance } from './types';

const NUMBER_CLASS = 'h-[34px] px-2 py-0 text-right text-sm font-bold';

/** What the picked agent brings, in one line of chips. */
function AgentSummary({ agentId }: { agentId: string }) {
  const agent = useQuery({ queryKey: ['agent', agentId], queryFn: () => getAgent(agentId) });
  if (!agent.data) return null;
  const builtins = (agent.data.builtin_tools ?? []).map((entry) => entry.id);
  const toolCount = agent.data.tools.length;
  const tags = [
    agent.data.model_profile_name ?? 'Workspace default model',
    `${toolCount} tool${toolCount === 1 ? '' : 's'}`,
    ...(builtins.length ? [builtins.join(' · ')] : []),
    `v${agent.data.version}`,
  ];
  return <TagList tags={tags} max={tags.length} />;
}

/** The Agent card: the picker, what it brings, and who it can delegate to. */
export function CrewLeadAgentField({
  instance,
  value,
  onChange,
  description,
  membersOnCanvas,
  onSelectStep,
  onAddMember,
}: {
  instance: NodeInstance;
  value: unknown;
  onChange: (value: unknown) => void;
  description?: string | null;
  /** Members are drawn as tiles only on a crew canvas; elsewhere there is no
   *  tile to select, so the list is left out. */
  membersOnCanvas: boolean;
  onSelectStep?: (id: string) => void;
  onAddMember?: () => void;
}) {
  const agentId = value == null || value === '' ? null : String(value);
  const members = membersOnCanvas ? projectMembers(instance).memberNodes : [];
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <AgentReferenceControl value={value} onChange={onChange} description={description} />
        {agentId && <AgentSummary agentId={agentId} />}
      </div>
      {membersOnCanvas && (
        <div className="flex flex-col gap-1.5" data-testid="crew-lead-members">
          <span className="text-sm font-bold text-ink">Members</span>
          {members.length > 0 && (
            <RowList className="overflow-hidden rounded-md border border-line">
              {members.map((member) => (
                <Row
                  key={member.id}
                  className="px-3 py-2"
                  icon={<IconChip icon={Users} size={28} tone="neutral" />}
                  title={member.name || 'Unnamed member'}
                  meta={
                    member.toolCount
                      ? `${member.toolCount} tool${member.toolCount === 1 ? '' : 's'}`
                      : 'No tools of its own'
                  }
                  actions={
                    onSelectStep && (
                      <button
                        type="button"
                        className="touch-target rounded-btn px-2 py-1 text-sm font-semibold text-brand-ink hover:bg-brand-soft"
                        onClick={() => onSelectStep(memberNodeId(instance.id, member.index))}
                      >
                        Open
                      </button>
                    )
                  }
                />
              ))}
            </RowList>
          )}
          {onAddMember && <RowAddButton label="Add member" onClick={onAddMember} />}
          <p className="text-xs leading-snug text-ink-3">
            {members.length
              ? 'Each member is a tile beside the lead on the canvas.'
              : 'No members yet — the lead works alone until you add one.'}
          </p>
        </div>
      )}
    </div>
  );
}

type AnswerMode = 'text' | 'structured';

function hasFields(value: unknown): boolean {
  if (value == null || value === '') return false;
  if (typeof value === 'string') return value.trim() !== '';
  if (typeof value !== 'object') return false;
  const properties = (value as { properties?: unknown }).properties;
  return Boolean(properties && typeof properties === 'object' && Object.keys(properties).length);
}

/** The Answer card: a paragraph by default, fields once asked for. Switching
 *  back to Text clears the fields — undo brings them back. */
export function AnswerShapeField({
  value,
  onChange,
}: {
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const [asked, setAsked] = useState(false);
  const mode: AnswerMode = asked || hasFields(value) ? 'structured' : 'text';
  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm font-bold text-ink">Answer as</span>
        <SegmentedTabs<AnswerMode>
          aria-label="Answer as"
          value={mode}
          onChange={(next) => {
            setAsked(next === 'structured');
            if (next === 'text' && value != null) onChange(null);
          }}
          options={[
            { value: 'text', label: 'Text' },
            { value: 'structured', label: 'Structured fields' },
          ]}
        />
      </div>
      {mode === 'text' ? (
        <p className="text-sm leading-relaxed text-ink-2">
          The crew replies in a paragraph. When it runs as a Crew step, later steps read it as{' '}
          <code className="rounded-sm bg-surface-2 px-1 font-mono text-xs">answer</code>.
        </p>
      ) : (
        <SchemaBuilder
          label="Fields"
          description="The crew fills these instead of writing a paragraph. When it runs as a Crew step, they are the step's output."
          value={value}
          onChange={onChange}
          sample={ANSWER_SAMPLE}
          framed
        />
      )}
    </div>
  );
}

const ANSWER_SAMPLE = {
  prompt: 'Paste one answer you want the crew to give. Tick the fields it must always fill.',
  placeholder: '{\n  "summary": "…",\n  "sources": ["https://…"]\n}',
  action: 'Paste an example answer',
};

const UNITS = [
  { value: 'minutes', label: 'minutes', seconds: 60 },
  { value: 'hours', label: 'hours', seconds: 3600 },
  { value: 'days', label: 'days', seconds: 86_400 },
] as const;
type Unit = (typeof UNITS)[number]['value'];

/** The largest unit the stored seconds divide into evenly. */
function unitFor(seconds: number): Unit {
  for (const unit of [...UNITS].reverse()) {
    if (seconds > 0 && seconds % unit.seconds === 0) return unit.value;
  }
  return 'minutes';
}

/** A control's error wiring: `aria-invalid` paints the house error border
 *  (the house `Input`), `aria-describedby` reads the row's message. */
export interface InvalidProps {
  invalid?: boolean;
  describedBy?: string;
}

/** A wait, read in minutes/hours/days and stored in seconds. */
export function DurationInput({
  value,
  onChange,
  label,
  invalid,
  describedBy,
}: {
  value: unknown;
  onChange: (seconds: number | null) => void;
  label: string;
} & InvalidProps) {
  const seconds = typeof value === 'number' ? value : Number(value) || 0;
  const [unit, setUnit] = useState<Unit>(() => unitFor(seconds));
  const factor = UNITS.find((entry) => entry.value === unit)!.seconds;
  const amount = value == null || value === '' ? '' : String(+(seconds / factor).toFixed(2));
  return (
    <div className="flex items-center gap-1.5">
      <Input
        type="number"
        min={0}
        step="any"
        aria-label={label}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? describedBy : undefined}
        className={cn(NUMBER_CLASS, 'w-[72px]')}
        value={amount}
        onChange={(event) =>
          onChange(event.target.value === '' ? null : Number(event.target.value) * factor)
        }
      />
      <Select value={unit} onValueChange={(next) => setUnit(next as Unit)}>
        <SelectTrigger aria-label={`${label} unit`} className="h-[34px] w-[104px] py-0 text-sm">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {UNITS.map((entry) => (
            <SelectItem key={entry.value} value={entry.value}>
              {entry.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

/** A whole number of turns, at least one. */
export function TurnsInput({
  value,
  onChange,
  label,
  invalid,
  describedBy,
}: {
  value: unknown;
  onChange: (turns: number | null) => void;
  label: string;
} & InvalidProps) {
  return (
    <Input
      type="number"
      min={1}
      step={1}
      aria-label={label}
      aria-invalid={invalid || undefined}
      aria-describedby={invalid ? describedBy : undefined}
      className={cn(NUMBER_CLASS, 'w-[80px]')}
      value={value == null ? '' : String(value)}
      onChange={(event) =>
        onChange(event.target.value === '' ? null : Number(event.target.value))
      }
    />
  );
}

/** A dollar amount; empty means no limit. */
export function MoneyInput({
  value,
  onChange,
  label,
  invalid,
  describedBy,
}: {
  value: unknown;
  onChange: (amount: number | null) => void;
  label: string;
} & InvalidProps) {
  return (
    <div
      className={cn(
        'flex h-[34px] w-[120px] items-center overflow-hidden rounded-btn border bg-surface',
        invalid ? 'border-danger' : 'border-line-2 focus-within:border-brand',
      )}
    >
      <span className="flex h-full items-center border-r border-line bg-surface-2 px-2 text-sm text-ink-3">
        $
      </span>
      <Input
        type="number"
        min={0}
        step="0.01"
        aria-label={label}
        placeholder="No limit"
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? describedBy : undefined}
        className="h-full min-w-0 flex-1 rounded-none border-0 bg-transparent px-2 py-0 text-right text-sm font-bold shadow-none placeholder:font-normal focus:shadow-none"
        value={value == null ? '' : String(value)}
        onChange={(event) =>
          onChange(event.target.value === '' ? null : Number(event.target.value))
        }
      />
    </div>
  );
}
