/**
 * F3 (conversation-debugging Phase 1): one turn of a crew run as a step tree:
 * the turn, then each thing the lead did in order, with a delegation's member
 * steps indented under it. The left pane lists these and the inspector shows
 * the selected one.
 *
 * Built on `traceItems`, so a delegation's grouping (on `delegation_id`) and a
 * tool call's pairing with its result are the trace's own, not a second
 * reading of the same events. Guardrail decisions are not steps: they stay in
 * the turn's checks. A member's returned result is not a step either: it is the
 * delegation's output, so it moves onto the delegation's node.
 */

import type { RunEventOut } from '../../lib/flows';
import { isTraceCheckError } from '../../lib/guardrails';
import { splitChecks, type ToolCall } from './trace-shape';
import { pairItems, traceItems, type TraceItem } from './AgentTracePanel';

export type StepKind = 'turn' | 'call' | 'tool' | 'delegation' | 'said' | 'think' | 'other';

export interface StepNode {
  /** Stable within a run: `turn`, or the seq of the event the step starts at. */
  id: string;
  kind: StepKind;
  /** 0 for the turn, 1 for the lead's steps, 2 for a member's. */
  depth: 0 | 1 | 2;
  /** Who did it: `null` is the lead. A delegation's is the member it asked. */
  member: string | null;
  /** The event for a model call, a thought, a reply, or anything else. */
  event?: RunEventOut;
  /** A tool step: the call and the result that answered it. */
  call?: ToolCall;
  /** A delegation step. */
  delegation?: {
    act: RunEventOut;
    /** What the member handed back; `null` while out, or never. */
    result: RunEventOut | null;
    open: boolean;
    stepCount: number;
  };
}

export interface TurnTree {
  nodes: StepNode[];
  /** The turn's guardrail decisions, shown on the turn. */
  checks: RunEventOut[];
  /** What the person said: the turn's first `human_message`. */
  asked: RunEventOut | null;
}

function callIdOf(event: RunEventOut): string | null {
  const value = event.payload.call_id;
  return typeof value === 'string' && value ? value : null;
}

function nodeOfEvent(event: RunEventOut, depth: 1 | 2): StepNode | null {
  const base = { id: String(event.seq), depth, member: event.member, event };
  switch (event.event) {
    case 'llm_call':
      return { ...base, kind: 'call' };
    case 'think':
      return { ...base, kind: event.payload.said === true ? 'said' : 'think' };
    case 'act':
      // An act with no call id was never paired: still a step, with no result.
      if (event.payload.act_type === 'delegate') {
        return {
          ...base,
          kind: 'delegation',
          member: String(event.payload.target ?? '') || null,
          delegation: { act: event, result: null, open: false, stepCount: 0 },
        };
      }
      return { ...base, kind: 'tool', call: { act: event, result: null } };
    case 'observe':
    case 'awaiting_human':
    case 'human_message':
      return { ...base, kind: 'other' };
    default:
      return null;
  }
}

function nodeOfItem(item: TraceItem, depth: 1 | 2): StepNode | null {
  if (item.kind === 'tool') {
    return {
      id: String(item.call.act.seq),
      kind: 'tool',
      depth,
      member: item.call.act.member,
      call: item.call,
    };
  }
  if (item.kind === 'event') return nodeOfEvent(item.event, depth);
  return null;
}

export function turnTree(events: readonly RunEventOut[]): TurnTree {
  const { checks, rest } = splitChecks(events);
  const asked = rest.find((event) => event.event === 'human_message') ?? null;
  const top = traceItems(rest);
  // A delegation's result is the observe whose call id is the delegation's.
  const results = new Map<string, RunEventOut>();
  for (const item of top) {
    if (item.kind === 'event' && item.event.event === 'observe') {
      const id = callIdOf(item.event);
      if (id) results.set(id, item.event);
    }
  }
  const delegated = new Set(
    top.flatMap((item) => (item.kind === 'delegation' ? [callIdOf(item.act) ?? ''] : [])),
  );

  const nodes: StepNode[] = [{ id: 'turn', kind: 'turn', depth: 0, member: null }];
  for (const item of top) {
    if (item.kind === 'delegation') {
      const callId = callIdOf(item.act) ?? '';
      nodes.push({
        id: String(item.act.seq),
        kind: 'delegation',
        depth: 1,
        member: String(item.act.payload.target ?? '') || null,
        delegation: {
          act: item.act,
          result: results.get(callId) ?? null,
          open: item.open,
          stepCount: item.steps.length,
        },
      });
      const steps = pairItems(item.steps.map((event) => ({ kind: 'event' as const, event })));
      for (const step of steps) {
        const node = nodeOfItem(step, 2);
        if (node) nodes.push(node);
      }
      continue;
    }
    if (item.kind === 'event' && item.event === asked) continue;
    if (item.kind === 'event' && item.event.event === 'observe') {
      const id = callIdOf(item.event);
      if (id && delegated.has(id)) continue;
    }
    const node = nodeOfItem(item, 1);
    if (node) nodes.push(node);
  }
  return { nodes, checks, asked };
}

/** The same agent's model call before this one, for "new since the previous
 *  call". `null` for its first. */
export function previousCall(nodes: readonly StepNode[], node: StepNode): StepNode | null {
  if (node.kind !== 'call') return null;
  const index = nodes.indexOf(node);
  for (let i = index - 1; i >= 0; i -= 1) {
    const other = nodes[i];
    if (other.kind === 'call' && other.member === node.member) return other;
  }
  return null;
}

/** Where a failed run stopped: the last delegation that never came back. */
export function openingStep(nodes: readonly StepNode[], runStatus: string): string {
  if (runStatus !== 'failed') return 'turn';
  const open = [...nodes].reverse().find((node) => node.delegation?.open);
  return open?.id ?? 'turn';
}

/** When an event happened: its own `ts`, which the worker stamps as it
 *  happens. `created_at` is when the row was written, and a segment's events
 *  are written together, so a tool's act and result can share one. */
export function eventTime(event: RunEventOut): string {
  const ts = event.payload.ts;
  return typeof ts === 'string' && ts ? ts : event.created_at;
}

/** A step's duration in ms, when its events say: a model call's own, a tool's
 *  act-to-result, a delegation's ask-to-return. */
export function stepDuration(node: StepNode): number | null {
  if (node.kind === 'call') {
    const ms = node.event?.payload.duration_ms;
    return typeof ms === 'number' ? ms : null;
  }
  const span = (from: RunEventOut, to: RunEventOut | null | undefined) => {
    if (!to) return null;
    const ms = Date.parse(eventTime(to)) - Date.parse(eventTime(from));
    return Number.isFinite(ms) && ms >= 0 ? ms : null;
  };
  if (node.kind === 'tool' && node.call) return span(node.call.act, node.call.result);
  if (node.kind === 'delegation' && node.delegation) {
    return span(node.delegation.act, node.delegation.result);
  }
  return null;
}

/** A model call's tokens, in and out together. */
export function callTokens(node: StepNode): number {
  const payload = node.event?.payload ?? {};
  const n = (value: unknown) => (typeof value === 'number' ? value : 0);
  return n(payload.tokens_in) + n(payload.tokens_out);
}

/** F6: when a step ran, in epoch ms, or `null` when its events don't say. A
 *  model call's event is stamped as the call returns, so it started
 *  `duration_ms` earlier; a tool or a delegation runs from its act to the
 *  event that answered it. */
export function stepSpan(node: StepNode): { start: number; end: number } | null {
  const at = (event: RunEventOut | null | undefined) => {
    const ms = event ? Date.parse(eventTime(event)) : NaN;
    return Number.isFinite(ms) ? ms : null;
  };
  const took = stepDuration(node);
  if (took === null) return null;
  if (node.kind === 'call') {
    const end = at(node.event);
    return end === null ? null : { start: end - took, end };
  }
  const start = at(node.kind === 'tool' ? node.call?.act : node.delegation?.act);
  return start === null ? null : { start, end: start + took };
}

/** F6: one bar of a turn's "where the time went", as fractions of the turn. */
export interface TimelineBar {
  id: string;
  label: string;
  /** Where the bar starts and how long it is, each 0–1 of the turn. */
  offset: number;
  width: number;
  ms: number;
}

/**
 * The lead's own steps (its model calls, its tools, the members it asked) laid
 * out on the turn's span: from the person's message, or the first step when
 * that wasn't stored, to the last step's end. A member's own steps sit inside
 * its delegation's bar, so they are left out. Empty when nothing has a span.
 */
export function turnTimeline(tree: TurnTree): TimelineBar[] {
  const spans = tree.nodes.flatMap((node) => {
    if (node.depth !== 1) return [];
    const span = stepSpan(node);
    return span ? [{ node, ...span }] : [];
  });
  if (spans.length === 0) return [];
  const asked = tree.asked ? Date.parse(eventTime(tree.asked)) : NaN;
  const first = Math.min(...spans.map((span) => span.start));
  const from = Number.isFinite(asked) ? Math.min(asked, first) : first;
  const to = Math.max(...spans.map((span) => span.end));
  const total = Math.max(to - from, 1);
  return spans.map(({ node, start, end }) => ({
    id: node.id,
    label: stepTitle(node),
    offset: (start - from) / total,
    width: (end - start) / total,
    ms: end - start,
  }));
}

/** A step's name, as the tree and the inspector's heading both say it. */
export function stepTitle(node: StepNode): string {
  const who = node.member ?? 'lead';
  switch (node.kind) {
    case 'turn':
      return 'This turn';
    case 'call':
      return `Model call · ${who}`;
    case 'tool':
      return String(node.call?.act.payload.target ?? 'Tool');
    case 'delegation':
      return `Asked ${node.member ?? 'a member'}`;
    case 'said':
      return node.member ? `${node.member} said` : 'Reply';
    case 'think':
      return node.member ? `${node.member} thought` : 'Thought';
    default:
      if (node.event?.event === 'awaiting_human') return 'Waited for a person';
      if (node.event?.event === 'human_message') return 'A person replied';
      return 'Result';
  }
}

/** Where a step sits: `Turn › lead › Fact Checker`. */
export function stepPath(node: StepNode): string {
  if (node.kind === 'turn') return 'Turn';
  const owner = node.depth === 2 || node.kind === 'delegation' ? node.member : null;
  return owner ? `Turn › lead › ${owner}` : 'Turn › lead';
}

/** What the lead said to the person last in this turn (B1's `said` think), or
 *  `null` for a run from before it was stored. */
export function turnReply(tree: TurnTree): string | null {
  const said = [...tree.nodes].reverse().find((node) => node.kind === 'said' && !node.member);
  const text = said?.event?.payload.summary;
  return typeof text === 'string' && text ? text : null;
}

/** F2: a turn's strip, as far as its events say: who was asked, which tools
 *  ran (each once, in first-use order), and what the checks did. Tokens and
 *  time are the run row's, which has them without the events. */
export interface TurnStrip {
  members: string[];
  tools: string[];
  checksActed: number;
  checksErrored: number;
}

export function turnStrip(tree: TurnTree): TurnStrip {
  const members: string[] = [];
  const tools: string[] = [];
  for (const node of tree.nodes) {
    if (node.kind === 'delegation' && node.member && !members.includes(node.member)) {
      members.push(node.member);
    }
    const tool = node.kind === 'tool' ? String(node.call?.act.payload.target ?? '') : '';
    if (tool && !tools.includes(tool)) tools.push(tool);
  }
  // A check that errored did not act (B2's "couldn't run").
  const errored = tree.checks.filter((check) => isTraceCheckError(check.payload)).length;
  return { members, tools, checksActed: tree.checks.length - errored, checksErrored: errored };
}
