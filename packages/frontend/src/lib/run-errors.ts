/**
 * T3.2: what a failed run says to the person looking at it.
 *
 * The worker classifies every failure into `category.reason` (the SDK's
 * `tamtree_kernel.errors` taxonomy) and puts the record on the run row and the
 * `run_failed` event alike. This module is the one place that turns that
 * record into words, because the interesting decision is not visual — it is
 * *blame*:
 *
 * - `workflow` / `resource` are the tenant's to fix, so the copy is actionable
 *   and carries the worker's own message (already domain-level, never Python);
 * - `platform` is ours, so the copy apologises, says plainly that the workflow
 *   is not at fault, and shows the `ERR-` ref to quote in a ticket;
 * - `transient` is ours too, but re-running can genuinely fix it, so the copy
 *   says so.
 *
 * Copy is keyed by *category* with optional per-code overrides. A code this
 * build has never heard of therefore still renders correctly — it degrades to
 * its category's copy — which is what lets the taxonomy stay append-only in
 * the SDK without a frontend release.
 */

export type ErrorCategory = 'workflow' | 'resource' | 'platform' | 'transient';

const CATEGORIES: ReadonlySet<string> = new Set([
  'workflow',
  'resource',
  'platform',
  'transient',
]);

/** A failure as the UI needs it: already-decided blame, plus its coordinates. */
export interface RunFailure {
  code: string;
  category: ErrorCategory;
  /** The worker's sentence. Sanitized already for `platform`/`transient`. */
  message: string;
  /** The `ERR-` support handle, when the fault was ours to own. */
  ref: string | null;
  /** The node to highlight on the canvas, when the fault has coordinates. */
  nodeId: string | null;
  /** How many attempts were made — 1 unless a transient fault was retried. */
  attempt: number;
  /** The model profile a provider refused, by name — the place its Test
   *  connection reproduces the failure and confirms the fix. */
  modelProfile: string | null;
}

/**
 * The category a code belongs to, from its prefix.
 *
 * Deriving rather than trusting a `category` field keeps one rule in one place:
 * a run that failed before the field shipped, or an emitter that predates the
 * taxonomy (`composer_failed`), still classifies — and an unrecognised prefix
 * is *ours*, never blamed on the tenant.
 */
export function categoryOf(code: string): ErrorCategory {
  const prefix = code.split('.')[0];
  return CATEGORIES.has(prefix) ? (prefix as ErrorCategory) : 'platform';
}

const str = (value: unknown): string | null =>
  typeof value === 'string' && value.length > 0 ? value : null;

/**
 * Read a run's `error` bag into a `RunFailure`, or null when the run did not
 * fail this way (`runs.error` also holds a cancel's plain reason, which is not
 * a classified fault and must not be dressed up as one).
 */
export function parseRunFailure(error: Record<string, unknown> | null | undefined): RunFailure | null {
  if (!error) return null;
  const code = str(error.code);
  if (!code) return null;
  const attempt = Number(error.attempt);
  return {
    code,
    category: categoryOf(code),
    message: str(error.message) ?? 'This run failed.',
    ref: str(error.ref),
    nodeId: str(error.node_id),
    attempt: Number.isFinite(attempt) && attempt > 0 ? attempt : 1,
    modelProfile: str(error.model_profile),
  };
}

/**
 * A failed *step*, as its `error` bag describes it.
 *
 * The run-level banner above answers "whose problem is this?"; a step failure
 * has already been blamed and answers the next question — *what exactly*, and
 * where to go and change it. The worker sends the pieces separately (§6.7
 * expression errors carry the parameter, the expression as written, and the
 * next move) precisely so this surface can lay them out instead of running
 * them together into one sentence.
 */
export interface StepFailure {
  /** What went wrong, in the author's own terms. Never an interpreter message. */
  message: string;
  /** The parameter that held the failing expression, when it was one. */
  field: string | null;
  /** The expression as written, without its `{{ }}`. */
  expression: string | null;
  /** The suggested next move, when the worker had one. */
  hint: string | null;
  /** A Code step: the line of its code it broke on, 1-based — the number the
   *  editor's gutter shows. The bag is stringified, so this is parsed back. */
  line: number | null;
}

/** A bag value that is a positive whole number, as a number — `null` for
 *  anything else, including the absent key every non-Code step has. */
function positiveInt(value: unknown): number | null {
  const text = str(value);
  if (text === null || !/^[1-9]\d*$/.test(text)) return null;
  return Number(text);
}

/** Read a failed step's `error` bag. Always returns something to show — a step
 *  that failed with an unreadable bag still says so. */
export function parseStepFailure(error: Record<string, unknown> | null | undefined): StepFailure {
  const message = str(error?.message);
  return {
    message: message ?? (error ? JSON.stringify(error) : 'This step failed.'),
    field: str(error?.field),
    expression: str(error?.expression),
    hint: str(error?.hint),
    line: positiveInt(error?.line),
  };
}

interface FailureCopy {
  /** Banner heading — the answer to "whose problem is this?" in four words. */
  title: string;
  /** What to say above the worker's own message. */
  lead: (failure: RunFailure) => string;
  /** Whether the worker's message is worth showing the tenant verbatim. */
  showMessage: boolean;
  /** Amber for "you can fix this", red for "we broke it". */
  tone: 'warn' | 'danger';
  /** Short label for the runs-list chip. */
  chip: string;
}

const CATEGORY_COPY: Record<ErrorCategory, FailureCopy> = {
  workflow: {
    title: 'This run failed because of a problem in the workflow',
    lead: () => 'The workflow could not run as written. Fix it and run again.',
    showMessage: true,
    tone: 'warn',
    chip: 'Workflow',
  },
  resource: {
    title: 'This run failed because something it needs is missing',
    // T4.3: publish now refuses a flow whose references do not resolve, so a
    // `resource` fault at *run* time means they stopped resolving afterwards —
    // validity is point-in-time. Saying so is the difference between "you
    // shipped something broken" and "something moved underneath you", and it
    // names the move that re-checks it.
    lead: () =>
      'The workflow points at something that has since been deleted or unpublished — it' +
      ' resolved when this workflow was published. Re-publish to re-check its references.',
    showMessage: true,
    tone: 'warn',
    chip: 'Missing',
  },
  platform: {
    title: 'This run failed due to an internal platform error',
    lead: () => 'Your workflow is not the cause. We have the details and a support reference.',
    // The worker's sentence for a platform fault is the fixed template — it
    // repeats the ref the banner already shows and says nothing else.
    showMessage: false,
    tone: 'danger',
    chip: 'Platform',
  },
  transient: {
    title: 'This run failed due to a temporary infrastructure problem',
    lead: (failure) =>
      failure.attempt > 1
        ? `We tried ${failure.attempt} times. Your workflow is not the cause — re-running may succeed.`
        : 'Your workflow is not the cause — re-running may succeed.',
    showMessage: false,
    tone: 'danger',
    chip: 'Temporary',
  },
};

/**
 * Per-code overrides. Deliberately near-empty: a code earns an entry here only
 * when its category's copy would leave the reader without their next move.
 */
const CODE_COPY: Record<string, Partial<FailureCopy>> = {
  'resource.flow_unpublished': {
    title: 'This run failed because a workflow it calls is not published',
    lead: () => 'Publish the workflow it calls, then run this one again.',
  },
  'resource.agent_unresolvable': {
    title: 'This run failed because an agent could not be resolved',
    lead: () => 'The agent it names is missing, archived, or not available to this workspace.',
  },
  // The worker's sentence is accurate but speaks instance-admin ("not on the
  // egress allowlist", "egress to '…' is blocked"), and the author's next move
  // is not to edit the workflow — it is to check the address or ask for it to
  // be allowed. Without this, the category lead ("fix it and run again") sends
  // them looking for a mistake in a URL that may be perfectly correct.
  'workflow.egress_blocked': {
    title: 'This run failed because it could not reach an address',
    lead: () =>
      'The workflow tried to reach an address this instance does not allow. Check the' +
      ' address, or ask an administrator to allow it.',
  },
  // §17.13: nothing in the workflow is wrong to "fix". The step handed its work
  // off and the other side never answered, so the next move is on that side —
  // or a longer wait.
  'workflow.wait_timeout': {
    title: 'This run failed because a step stopped waiting',
    lead: () =>
      'A step waited for a callback or a job to finish, and it did not arrive in time. Check' +
      ' that the function calls back, or give the step a longer wait.',
  },
  // A model provider refused a profile. Nothing was deleted or unpublished, so
  // the `resource` lead ("re-publish to re-check its references") is the wrong
  // move: the fix is in the provider account or the profile's credential, and
  // the provider's own sentence below says which.
  'resource.model_access_denied': {
    title: 'This run failed because the model provider refused access',
    lead: () =>
      'The provider rejected the credentials, permissions or billing on a model profile. Its' +
      ' reason is below. Fix it in your provider account or the profile’s credential, then run' +
      ' again.',
    chip: 'Model access',
  },
  'resource.model_not_found': {
    title: 'This run failed because a model is not available',
    lead: () =>
      'The model profile names a model the provider does not offer to this account or region.',
    chip: 'Model missing',
  },
  // The transient lead (with its attempt count) still fits; only the title
  // names what was unavailable. D-E3 still hides the message.
  'transient.llm_provider': {
    title: 'This run failed because the model provider was unavailable',
  },
};

export interface ResolvedFailureCopy extends Omit<FailureCopy, 'lead'> {
  lead: string;
}

/** The words for one failure — category copy, with any per-code override on top. */
export function failureCopy(failure: RunFailure): ResolvedFailureCopy {
  const base = CATEGORY_COPY[failure.category];
  const override = CODE_COPY[failure.code] ?? {};
  return {
    title: override.title ?? base.title,
    lead: (override.lead ?? base.lead)(failure),
    showMessage: override.showMessage ?? base.showMessage,
    tone: override.tone ?? base.tone,
    chip: override.chip ?? base.chip,
  };
}
