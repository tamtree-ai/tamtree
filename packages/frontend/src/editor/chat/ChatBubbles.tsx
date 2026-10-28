/**
 * Crew chat panel bubbles (P4.6) — thin renderers over §17.4 chat events,
 * styled to match demo/v2.0 crew-editor.html.
 */

import { useEffect, useRef, useState, type ReactNode } from 'react';

import { Button, Input } from '../../components/ui';
import { cn } from '../../lib/utils';
import type {
  AnswerCitation,
  AwaitingHumanState,
  ChatItem,
  PendingTool,
  UsageState,
} from '../run';

export function UserBubble({ content }: { content: string }) {
  return (
    <div className="max-w-[78%] self-end rounded rounded-br-[4px] bg-brand px-3.5 py-2.5 text-sm leading-[1.55] text-white">
      {content}
    </div>
  );
}

export function AssistantBubble({
  content,
  streaming,
  citations,
}: {
  content: string;
  streaming?: boolean;
  citations?: AnswerCitation[];
}) {
  const bubble = (
    <div className="max-w-[78%] self-start whitespace-pre-line rounded rounded-bl-[4px] border border-line bg-surface px-3.5 py-2.5 text-sm leading-[1.55] text-ink">
      {citations?.length ? withCitationMarkers(content, citations) : content}
      {streaming && <span className="ml-0.5 inline-block animate-pulse text-ink-3">▍</span>}
    </div>
  );
  if (!citations?.length) return bubble;
  return (
    <div className="flex max-w-[78%] flex-col gap-1 self-start">
      {bubble}
      <details className="px-1 text-xs text-ink-2">
        <summary className="cursor-pointer">
          {citations.length === 1 ? '1 source' : `${citations.length} sources`}
        </summary>
        <ol className="mt-1 list-decimal space-y-1.5 pl-5">
          {citations.map((c) => (
            <li key={c.n} value={c.n}>
              {isHttp(c.uri) ? (
                <a href={c.uri} target="_blank" rel="noopener noreferrer" className="underline">
                  {citationLabel(c)}
                </a>
              ) : (
                <span>{citationLabel(c)}</span>
              )}
              {isHttp(c.image_ref) && (
                <>
                  {' · '}
                  <a href={c.image_ref} target="_blank" rel="noopener noreferrer" className="underline">
                    View page
                  </a>
                </>
              )}
              {c.snippet && <p className="mt-0.5 text-ink-3">{c.snippet}</p>}
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}

/** `Handbook, p. 4`: what a citation marker's tooltip and the source list say. */
export function citationLabel(citation: AnswerCitation): string {
  const name = citation.title || citation.uri || `Source ${citation.n}`;
  return citation.page !== undefined ? `${name}, p. ${citation.page}` : name;
}

function isHttp(url: string | undefined): url is string {
  return typeof url === 'string' && /^https?:\/\//i.test(url);
}

/** The answer with each cited `[n]` as a superscript naming its source; a
 *  number the run did not cite stays as typed. React nodes, never HTML. */
function withCitationMarkers(content: string, citations: AnswerCitation[]): ReactNode[] {
  const byNumber = new Map(citations.map((c) => [c.n, c]));
  const out: ReactNode[] = [];
  let last = 0;
  for (const match of content.matchAll(/\[(\d{1,3})\](?!\()/g)) {
    const citation = byNumber.get(Number(match[1]));
    if (!citation || match.index === undefined) continue;
    out.push(content.slice(last, match.index));
    out.push(
      <sup key={match.index} title={citationLabel(citation)} className="cursor-help text-ink-2">
        [{citation.n}]
      </sup>,
    );
    last = match.index + match[0].length;
  }
  out.push(content.slice(last));
  return out;
}

function TraceBubble({
  tag,
  children,
  className,
}: {
  tag: string;
  children: ReactNode;
  className: string;
}) {
  return (
    <div
      className={cn(
        'flex max-w-[85%] items-baseline gap-2 self-start rounded-btn px-[11px] py-1.5 text-sm',
        className,
      )}
    >
      <span className="shrink-0 text-xs font-bold tracking-[0.05em]">{tag}</span>
      <span className="min-w-0">{children}</span>
    </div>
  );
}

export function ThinkBubble({ iteration, summary }: { iteration: number; summary: string }) {
  return (
    <TraceBubble tag="THINKING" className="bg-neutral-soft text-ink-2">
      {summary} (step {iteration})
    </TraceBubble>
  );
}

export function ActBubble({
  actType,
  target,
}: {
  actType: 'tool' | 'delegate';
  target: string;
}) {
  const tag = actType === 'delegate' ? 'HANDOFF' : 'TOOL';
  return (
    <TraceBubble tag={tag} className="bg-running-soft text-running-ink">
      {actType === 'delegate' ? (
        <>→ {target}</>
      ) : (
        <span className="font-mono text-xs">{target}</span>
      )}
    </TraceBubble>
  );
}

export function ObserveBubble({
  summary,
  member,
}: {
  summary: string;
  member?: string | null;
}) {
  return (
    <TraceBubble
      tag="SAW"
      className="border border-dashed border-line-2 bg-surface-2 text-ink-3"
    >
      {member ? (
        // CW5: a member's returned result is chipped with the member's name.
        <>
          <span className="mr-1.5 rounded bg-neutral-soft px-1 text-xs font-semibold text-ink-2">
            {member}
          </span>
          {summary}
        </>
      ) : (
        summary
      )}
    </TraceBubble>
  );
}

export function RetractedBubble() {
  // CW7: shown in place of an answer an async guardrail retracted.
  return (
    <div className="max-w-[85%] self-start rounded-btn border border-dashed border-line-2 bg-surface-2 px-[11px] py-1.5 text-sm italic text-ink-3">
      This message was retracted by a guardrail.
    </div>
  );
}

export function GuardrailBadge({
  rule,
  action,
  detail,
}: {
  rule: string;
  action: string;
  detail: string | null;
}) {
  return (
    <TraceBubble tag="CHECK" className="bg-warn-soft text-warn-ink">
      {rule} — {action}
      {detail ? ` (${detail})` : ''}
    </TraceBubble>
  );
}

/** §20.3: the op glyph on a composer edit chip. Unknown ops still render —
 *  the wire enum can grow ahead of the panel. */
const FLOW_EDIT_GLYPH: Record<string, string> = {
  add_node: '＋',
  update_node: '✎',
  remove_node: '−',
  add_connection: '→',
  remove_connection: '⇷',
  set_flow_settings: '⚙',
};

export function FlowEditChip({ op, summary }: { op: string; summary: string }) {
  // Deliberately quieter than a trace bubble: these stream in a burst of five
  // or ten per turn, and the assistant's summary is what the user reads.
  return (
    <div className="flex max-w-[85%] items-baseline gap-2 self-start rounded-btn border border-line-2 bg-surface-2 px-[11px] py-1.5 text-sm text-ink-2">
      <span aria-hidden className="shrink-0 text-xs text-ink-3">
        {FLOW_EDIT_GLYPH[op] ?? '•'}
      </span>
      <span className="min-w-0">{summary}</span>
      <span aria-hidden className="shrink-0 text-good-ink">
        ✓
      </span>
    </div>
  );
}

export function AwaitingBanner({ state }: { state: AwaitingHumanState }) {
  const title =
    state.kind === 'approval' && state.pendingTool
      ? `Waiting for approval: ${state.pendingTool.name}`
      : 'Waiting for you';
  return (
    <div className="rounded-md border-[1.5px] border-warn bg-warn-soft px-4 py-3 text-sm text-warn-ink">
      <b className="mb-0.5 block">✋ {title}</b>
      {state.prompt}
    </div>
  );
}

export function RunBanner({
  status,
  message,
}: {
  status: 'succeeded' | 'failed' | 'cancelled';
  message?: string;
}) {
  return (
    <div
      className={cn(
        'rounded-md px-4 py-3 text-sm font-semibold',
        status === 'succeeded' && 'bg-good-soft text-good-ink',
        status === 'failed' && 'bg-danger-soft text-danger-ink',
        // Neutral, not danger: someone asked for this, it is not a fault.
        status === 'cancelled' && 'bg-surface-2 text-ink-2',
      )}
    >
      {status === 'succeeded'
        ? 'Run finished successfully'
        : status === 'cancelled'
          ? 'Run stopped'
          : (message ?? 'Run failed')}
    </div>
  );
}

export function UsageFooter({ usage }: { usage: UsageState | null }) {
  if (!usage) return null;
  return (
    <div className="mt-2.5 flex gap-3.5 border-t border-line pt-2 text-xs text-ink-3">
      <span>
        Tokens: <b className="text-ink-2">{usage.tokensIn + usage.tokensOut}</b>
      </span>
      <span>
        Cost: <b className="text-ink-2">${usage.costUsd.toFixed(4)}</b>
      </span>
    </div>
  );
}

function formatToolArgs(tool: PendingTool): string {
  try {
    return JSON.stringify(tool.args, null, 2);
  } catch {
    return '{}';
  }
}

export interface ApprovalCardProps {
  pendingTool: PendingTool;
  onApprove: () => void;
  onReject: (message: string) => void;
  onEdit: (editedArgs: Record<string, unknown>) => void;
  disabled?: boolean;
}

export function ApprovalCard({
  pendingTool,
  onApprove,
  onReject,
  onEdit,
  disabled,
}: ApprovalCardProps) {
  const [argsText, setArgsText] = useState(formatToolArgs(pendingTool));
  const [rejectNote, setRejectNote] = useState('');

  return (
    <div className="rounded-md border border-line bg-surface-2 p-3 text-sm">
      <p className="font-semibold text-ink">
        Approve <span className="font-mono text-sm">{pendingTool.name}</span>?
      </p>
      <pre className="mt-2 max-h-28 overflow-auto rounded bg-surface p-2 font-mono text-xs text-ink-2">
        {argsText}
      </pre>
      <label className="mt-2 block text-sm font-medium text-ink-3">Edit arguments</label>
      <textarea
        className="mt-1 w-full rounded-btn border border-line-2 bg-surface px-2 py-1.5 font-mono text-xs text-ink"
        rows={4}
        value={argsText}
        onChange={(event) => setArgsText(event.target.value)}
        disabled={disabled}
      />
      <div className="mt-2 flex flex-wrap gap-2">
        <Button size="sm" onClick={onApprove} disabled={disabled}>
          Approve
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            try {
              onEdit(JSON.parse(argsText) as Record<string, unknown>);
            } catch {
              /* keep editing */
            }
          }}
          disabled={disabled}
        >
          Approve with edits
        </Button>
        <Button
          size="sm"
          variant="danger"
          onClick={() => onReject(rejectNote)}
          disabled={disabled}
        >
          Reject
        </Button>
      </div>
      <Input
        className="mt-2"
        placeholder="Optional note when rejecting…"
        value={rejectNote}
        onChange={(event) => setRejectNote(event.target.value)}
        disabled={disabled}
      />
    </div>
  );
}

/** §20.3: the turn's leftovers, as a checklist. An item that names a step is a
 *  button — clicking it selects that step, which is where the credential or
 *  the missing value is actually filled in. Items that name nothing (a crew
 *  topology note, a deployment that cannot test-run code) stay plain text, so
 *  nothing looks clickable that does not lead anywhere. */
export function OpenItemsList({
  items,
  onSelectNode,
}: {
  items: { text: string; nodeId: string | null }[];
  onSelectNode?: (nodeId: string) => void;
}) {
  return (
    <div className="max-w-[85%] self-start rounded-md border border-line bg-surface-2 px-3 py-2.5">
      <p className="mb-1.5 text-sm font-medium text-ink-2">Open items</p>
      <ul className="flex flex-col gap-1">
        {items.map((item, index) => (
          <li
            key={`${index}-${item.text}`}
            className="flex items-baseline gap-1.5 text-sm text-ink-2"
          >
            <span aria-hidden className="shrink-0 text-ink-3">
              ◦
            </span>
            {item.nodeId && onSelectNode ? (
              <button
                type="button"
                className="text-left underline decoration-line-2 underline-offset-2 hover:text-ink"
                onClick={() => onSelectNode(item.nodeId!)}
              >
                {item.text}
              </button>
            ) : (
              <span>{item.text}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** R2-F-010: the three trace event types whose "summary" can be raw JSON —
 *  `_observe_summary` (packages/ai/tamtree_ai/events.py) falls back to
 *  `json.dumps` for any tool result that isn't already a string, which is
 *  exactly what a todo-list tool returns. Collapsing these behind an opt-in
 *  toggle sidesteps needing to parse or pretty-print that JSON: the noisy
 *  content never renders as primary UI, and an author who wants to see it
 *  still can. `guardrail`/`flow_edit` stay visible — they're findings, not
 *  raw internals. */
const TRACE_ITEM_TYPES: ReadonlySet<ChatItem['type']> = new Set(['think', 'act', 'observe']);

export function ChatMessageList({
  items,
  onSelectNode,
}: {
  items: ChatItem[];
  /** §20.3: makes open-item chips actionable. Absent for every other panel,
   *  which renders the same items as plain text. */
  onSelectNode?: (nodeId: string) => void;
}) {
  const [showTrace, setShowTrace] = useState(false);
  const hiddenCount = items.filter((item) => TRACE_ITEM_TYPES.has(item.type)).length;
  const visible = showTrace ? items : items.filter((item) => !TRACE_ITEM_TYPES.has(item.type));

  return (
    <div className="flex flex-col gap-2.5">
      {hiddenCount > 0 && (
        <button
          type="button"
          onClick={() => setShowTrace((was) => !was)}
          className="self-start text-xs font-medium text-ink-3 hover:text-ink hover:underline"
        >
          {showTrace ? 'Hide trace' : `Show trace (${hiddenCount} step${hiddenCount === 1 ? '' : 's'})`}
        </button>
      )}
      {visible.map((item) => {
        switch (item.type) {
          case 'user':
            return <UserBubble key={item.id} content={item.content} />;
          case 'assistant':
            return (
              <AssistantBubble
                key={item.id}
                content={item.content}
                streaming={item.streaming}
                citations={item.citations}
              />
            );
          case 'think':
            return (
              <ThinkBubble key={item.id} iteration={item.iteration} summary={item.summary} />
            );
          case 'act':
            return (
              <ActBubble key={item.id} actType={item.actType} target={item.target} />
            );
          case 'observe':
            return <ObserveBubble key={item.id} summary={item.summary} member={item.member} />;
          case 'guardrail':
            return (
              <GuardrailBadge
                key={item.id}
                rule={item.rule}
                action={item.action}
                detail={item.detail}
              />
            );
          case 'banner':
            return <RunBanner key={item.id} status={item.status} message={item.message} />;
          case 'retracted':
            return <RetractedBubble key={item.id} />;
          case 'flow_edit':
            return <FlowEditChip key={item.id} op={item.op} summary={item.summary} />;
          case 'open_items':
            return (
              <OpenItemsList key={item.id} items={item.items} onSelectNode={onSelectNode} />
            );
          default:
            return null;
        }
      })}
    </div>
  );
}

export interface ChatInputBarProps {
  enabled: boolean;
  placeholder: string;
  onSend: (content: string) => void;
  pending?: boolean;
  /** Incremented by the "Test chat" header control to focus this input
   *  (Task 1.1) — a crew has no test run, so its run affordance opens the chat. */
  focusSignal?: number;
  /** §20.3: load text into the draft without sending it — the composer's empty
   *  state offers example prompts the user is meant to edit before sending.
   *  Re-applied whenever `nonce` changes, so clicking the same example twice
   *  after typing over it still works. */
  prefill?: { text: string; nonce: number };
}

export function ChatInputBar({
  enabled,
  placeholder,
  onSend,
  pending,
  focusSignal,
  prefill,
}: ChatInputBarProps) {
  const [draft, setDraft] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const prefillNonce = prefill?.nonce ?? 0;
  const prefillText = prefill?.text ?? '';

  useEffect(() => {
    if (!prefillNonce) return;
    setDraft(prefillText);
    inputRef.current?.focus();
    // `prefillText` is deliberately not a dependency: the nonce is the signal,
    // so re-rendering with the same example does not overwrite the user's edit.
  }, [prefillNonce]);

  // Focus on each new signal (0 is the initial no-op). Skipped while disabled —
  // a mid-run input is not focusable, matching the `disabled` attribute below.
  useEffect(() => {
    if (!focusSignal || !enabled) return;
    inputRef.current?.focus();
  }, [focusSignal, enabled]);

  const submit = () => {
    const text = draft.trim();
    if (!text || !enabled || pending) return;
    onSend(text);
    setDraft('');
  };

  return (
    <div
      className={cn(
        'mt-3 flex items-center gap-2 rounded-md border border-line-2 bg-surface py-2 pr-2 pl-3.5',
        !enabled && 'opacity-55',
      )}
    >
      <input
        ref={inputRef}
        className="min-w-0 flex-1 border-0 bg-transparent text-sm text-ink outline-none placeholder:text-ink-3 disabled:cursor-not-allowed"
        placeholder={placeholder}
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            submit();
          }
        }}
        disabled={!enabled || pending}
      />
      <Button size="sm" onClick={submit} disabled={!enabled || pending || !draft.trim()}>
        Send
      </Button>
    </div>
  );
}
