/**
 * Send plan S7a/S7: what a run did, or is doing, to the outside world — the
 * words of the run-mode banner on the canvas and of the run chip's tag.
 *
 * While a run this session started is going, its mode comes from the plan the
 * send gate read before it started (`plannedMode`), so the banner is right
 * from the first event. A finished run — or one started elsewhere — is read
 * from its steps: a side-effecting step that ran as a dry run carries
 * `dryRun`; one that ran without it sent for real.
 */

import type { PlanStep } from '../lib/flows';
import type { RunProgress } from './run';

/** The run's side-effecting steps by what they will do (from its plan). */
export interface RunSendMode {
  live: string[];
  dry: string[];
}

export function plannedMode(plan: readonly PlanStep[] | null | undefined): RunSendMode | null {
  if (!plan) return null;
  const runs = plan.filter((step) => step.how === 'run' && step.mode);
  return {
    live: runs.filter((step) => step.mode === 'live').map((step) => step.node_id),
    dry: runs.filter((step) => step.mode !== 'live').map((step) => step.node_id),
  };
}

/** What the run's finished side-effecting steps did. */
export function ranMode(progress: RunProgress, sending: readonly string[]): { sent: string[]; dried: string[] } {
  const done = sending.filter((id) => progress.nodes[id]?.status === 'succeeded');
  return {
    sent: done.filter((id) => !progress.nodes[id]?.dryRun),
    dried: done.filter((id) => progress.nodes[id]?.dryRun),
  };
}

export interface RunModeBannerModel {
  tone: 'dry' | 'sending';
  text: string;
  /** Only the dry count, when a live run also keeps some steps dry. */
  dryNote: string | null;
  meta: string;
  /** Glows while true. */
  running: boolean;
}

const FINISHED = new Set(['succeeded', 'failed', 'cancelled']);

/** The banner for the run on screen, or null when it has nothing to say. */
export function runModeBanner(
  progress: RunProgress | null | undefined,
  sending: readonly string[],
  planned?: RunSendMode | null,
): RunModeBannerModel | null {
  if (!progress) return null;
  const running = !FINISHED.has(progress.status);
  const statuses = Object.values(progress.nodes);
  const settled = statuses.filter((node) => FINISHED.has(node.status) || node.status === 'skipped').length;

  if (running) {
    const ran = ranMode(progress, sending);
    const live = planned ? planned.live.length : ran.sent.length;
    const dry = planned ? planned.dry.length : ran.dried.length;
    if (live + dry === 0) return null;
    const meta = `step ${Math.min(settled + 1, progress.totalSteps)} of ${progress.totalSteps}`;
    if (live === 0) return { tone: 'dry', text: 'Dry run · nothing is sent', dryNote: null, meta, running };
    if (dry === 0) return { tone: 'sending', text: 'Live · sending for real', dryNote: null, meta, running };
    return { tone: 'sending', text: `Live · ${live} sending`, dryNote: `· ${dry} dry`, meta, running };
  }

  const { sent, dried } = ranMode(progress, sending);
  const failedLive = sending.some((id) => progress.nodes[id]?.status === 'failed' && !progress.nodes[id]?.dryRun);
  if (sent.length + dried.length === 0 && !failedLive && !(planned && planned.live.length + planned.dry.length > 0)) return null;
  const failedAt = Object.entries(progress.nodes).find(([, node]) => node.status === 'failed')?.[0];
  const meta =
    progress.status === 'failed'
      ? `stopped at ${failedAt ?? 'a step'}`
      : progress.status === 'cancelled'
        ? 'stopped'
        : `${settled} step${settled === 1 ? '' : 's'}`;
  // Nothing sent is not the same as a dry run: a live step that failed sent
  // nothing either. `dry_run` is stamped on a failed step too, so its absence
  // there means the step was going for real.
  if (sent.length === 0 && (failedLive || (planned?.live.length ?? 0) > 0)) {
    return {
      tone: 'sending',
      text: 'Live · nothing was sent',
      dryNote: dried.length > 0 ? `· ${dried.length} dry` : null,
      meta,
      running,
    };
  }
  if (sent.length === 0) return { tone: 'dry', text: 'Dry run · nothing was sent', dryNote: null, meta, running };
  return {
    tone: 'sending',
    text: `Live · ${sent.length} sent`,
    dryNote: dried.length > 0 ? `· ${dried.length} dry` : null,
    meta,
    running,
  };
}

/** S7: the run chip's tag — `Dry run`, `2 sent · 1 dry`, or nothing for an all-live run. */
export function runChipTag(progress: RunProgress | null | undefined, sending: readonly string[]): string | null {
  if (!progress) return null;
  const { sent, dried } = ranMode(progress, sending);
  if (dried.length === 0) return null;
  if (sent.length === 0) return 'Dry run';
  return `${sent.length} sent · ${dried.length} dry`;
}
