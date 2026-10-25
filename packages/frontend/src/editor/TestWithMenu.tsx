/**
 * Step Workbench 4.1 (D7, Q1): **Test with** — the editor's one data source.
 *
 * Whatever is chosen here is what the workbench shows, what Test step runs
 * on, where Continue from here starts, and what Run all runs. Sections:
 *
 * - **This flow's tests**, each with its last result (a pass/fail dot).
 * - Not past runs (run view modes, 2026-10-23): a run's data reaches the draft
 *   by saving the run as a test case, or by *Edit the draft with this data*
 *   while viewing it. A run picked here read as "open this run" and landed
 *   on the editable draft instead.
 * - **Payloads from other suites** — a gate suite is run-only here (O5), but
 *   its payloads can be *copied* into a new case of this flow.
 * - **+ New**: type or paste a payload, or generate one from the trigger's
 *   schema (labelled *synthetic*).
 *
 * A fresh flow with nothing to choose opens on "No test data yet".
 *
 * **Manage tests…** opens the flow's own suite on its Evals page, where cases
 * are renamed, edited and deleted (flow-test-management T1).
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ChevronDown, FlaskConical, ListChecks, Loader2, Plus, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router';

import {
  Button,
  Input,
  Menu,
  MenuCheckboxItem,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuTrigger,
  Modal,
  Textarea,
} from '../components/ui';
import { CaseIssuesNotice } from '../components/evals/CaseIssuesNotice';
import { fixAll, issuesBadge } from '../lib/case-issues';
import { FlowCaseEditor } from '../pages/FlowCaseEditor';
import {
  DEFAULT_CASE_NAME,
  type FlowCase,
  createFlowCase,
  flowSuitesKey,
  getFlowSuites,
  updateEvalCase,
} from '../lib/evals';
import { cn } from '../lib/utils';
import { edgeCases } from './edge-cases';
import { exampleFromSchema } from './schema-example';
import { shortRunId } from './use-editor-run';
import { useTestWith } from './use-test-with';

export interface TestWithMenuProps {
  flowId: string;
  /** The trigger's declared input schema, for "Generate from the trigger's schema". */
  triggerSchema?: Record<string, unknown> | null;
  /** The draft has pinned data, which is what a test uses when nothing is
   *  chosen; the label says so rather than "No test data yet". */
  hasPins?: boolean;
  /** Workbench redesign H3: `chip` is the step drawer's one test-case control —
   *  "● Default ▾", no "Test with" prefix — and carries the step's
   *  case scope below. The toolbar keeps the default rendering. */
  variant?: 'toolbar' | 'chip';
  /** H3: whose settings this step's panel edits while a case is loaded. The
   *  "Separate settings for this test" switch that used to be a band on top
   *  of Settings is the first item of the chip's menu. */
  scope?: CaseScope;
}

/** test-case-configuration K9, as the case chip carries it (H3). */
export interface CaseScope {
  /** Whether the case keeps its own settings for this step. */
  kept: boolean;
  onKeep: () => void;
  onRelease: () => void;
  saving: boolean;
  error: string | null;
}

export { flowSuitesKey };

function CaseDot({ testCase }: { testCase: FlowCase }) {
  const passed = testCase.last?.passed;
  return (
    <span
      aria-label={passed === undefined ? 'not run' : passed ? 'passed' : 'failed'}
      className={cn(
        'inline-block size-2 shrink-0 rounded-full',
        passed === undefined ? 'bg-line-2' : passed ? 'bg-good' : 'bg-danger',
      )}
    />
  );
}

/** A payload as a case input: a conversation case's `input`, or the trigger
 *  items of a workflow case. */
function payloadOf(testCase: FlowCase): Record<string, unknown> | null {
  const items = testCase.fixture?.trigger?.items;
  if (items && items.length > 0) {
    const first = items[0] as { json?: Record<string, unknown> };
    return first.json ?? null;
  }
  return Object.keys(testCase.input ?? {}).length > 0 ? testCase.input : null;
}

export function TestWithMenu({
  flowId,
  triggerSchema,
  hasPins = false,
  variant = 'toolbar',
  scope,
}: TestWithMenuProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { selection, chooseCase, clear } = useTestWith();
  const suites = useQuery({ queryKey: flowSuitesKey(flowId), queryFn: () => getFlowSuites(flowId) });
  const [draft, setDraft] = useState<{ name: string; json: string; synthetic: boolean } | null>(
    null,
  );
  const [draftError, setDraftError] = useState<string | null>(null);
  // test-case-configuration K7: a chosen case that no longer fits the
  // workflow says so at once, with its fixes, rather than failing on Run.
  const [unfit, setUnfit] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: (body: { name: string; payload: unknown; source: 'manual' | 'synthetic' }) =>
      createFlowCase(flowId, {
        name: body.name,
        source: body.source,
        fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: body.payload }] } },
      }),
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });
      setDraft(null);
      chooseCase(created.id);
    },
    onError: (error: unknown) =>
      setDraftError(error instanceof Error ? error.message : 'Could not save the test case'),
  });

  // 9.2: edge cases from the payload in use (the Default or chosen case's
  // trigger items), else from the trigger's schema.
  const generate = useMutation({
    mutationFn: async (base: Record<string, unknown>) => {
      for (const variant of edgeCases(base)) {
        await createFlowCase(flowId, {
          name: variant.name,
          source: 'synthetic',
          fixture: {
            v: 1,
            scope: { kind: 'flow' },
            trigger: { items: [{ json: variant.payload }] },
          },
        });
      }
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) }),
  });

  const own = suites.data?.own?.cases ?? [];
  const ownSuiteId = suites.data?.own?.suite.id;
  const gatePayloads = (suites.data?.gates ?? [])
    .filter((suite) => suite.run_only)
    .flatMap((suite) =>
      suite.cases
        .map((testCase) => ({ suite: suite.suite.name, testCase, payload: payloadOf(testCase) }))
        .filter((entry) => entry.payload !== null),
    );
  const empty = own.length === 0;
  const unfitCase = own.find((testCase) => testCase.id === unfit);
  const editingCase = own.find((testCase) => testCase.id === editing);

  const fixCase = useMutation({
    mutationFn: async (testCase: FlowCase) => {
      if (!testCase.fixture) return;
      await updateEvalCase(testCase.suite_id, testCase.id, {
        fixture: fixAll(testCase.fixture, testCase.issues ?? []),
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });
      setUnfit(null);
    },
  });

  const choose = (testCase: FlowCase) => {
    chooseCase(testCase.id);
    if ((testCase.issues?.length ?? 0) > 0) setUnfit(testCase.id);
  };

  const defaultCase = own.find((testCase) => testCase.name === DEFAULT_CASE_NAME);
  const selectedCase =
    selection.kind === 'case'
      ? own.find((testCase) => testCase.id === selection.caseId)
      : selection.kind === 'none'
        ? defaultCase
        : undefined;
  const label =
    selection.kind === 'case' || selectedCase
      ? (selectedCase?.name || 'Test case')
      : selection.kind === 'run'
        ? `Run #${shortRunId(selection.runId)}`
        : hasPins
          ? 'Pinned data'
          : empty
            ? 'No test data yet'
            : 'Choose test data';

  const openDraft = (synthetic: boolean, payload?: unknown) => {
    setDraftError(null);
    const json = synthetic
      ? exampleFromSchema((triggerSchema ?? { type: 'object' }) as Parameters<typeof exampleFromSchema>[0])
      : (payload ?? {});
    setDraft({
      name: synthetic ? 'Generated from the trigger schema' : '',
      json: JSON.stringify(json, null, 2),
      synthetic,
    });
  };

  const saveDraft = () => {
    if (!draft) return;
    let payload: unknown;
    try {
      payload = JSON.parse(draft.json);
    } catch {
      setDraftError('That is not valid JSON.');
      return;
    }
    create.mutate({
      name: draft.name || 'New test case',
      payload,
      source: draft.synthetic ? 'synthetic' : 'manual',
    });
  };

  return (
    <>
      <Menu>
        <MenuTrigger asChild>
          <Button
            variant="ghost"
            size="sm"
            data-testid="test-with-trigger"
            title={variant === 'chip' ? 'The test case this step is tested with' : undefined}
            className={cn(
              variant === 'chip' && 'rounded-full border border-line-2',
              variant === 'chip' && scope?.kept && 'border-brand/50 bg-brand-soft text-brand-ink hover:bg-brand-soft',
            )}
          >
            <FlaskConical className="h-4 w-4" aria-hidden />
            {variant === 'toolbar' && <span className="text-ink-3">Test with</span>}
            {variant === 'chip' && <span className="sr-only">Test case:</span>}
            {selectedCase && <CaseDot testCase={selectedCase} />}
            <span className="max-w-[12rem] truncate font-[650]">{label}</span>
            {(selectedCase?.issues?.length ?? 0) > 0 && (
              <AlertTriangle
                className="h-3.5 w-3.5 text-danger-ink"
                aria-label={issuesBadge(selectedCase?.issues ?? [])}
              />
            )}
            {variant === 'chip' && scope?.kept && (
              <span className="text-xs font-[650]">· separate settings</span>
            )}
            <ChevronDown className="h-3.5 w-3.5" aria-hidden />
          </Button>
        </MenuTrigger>
        <MenuContent align={variant === 'chip' ? 'end' : 'start'} className="min-w-[18rem]">
          {scope && (
            <>
              <MenuCheckboxItem
                checked={scope.kept}
                disabled={scope.saving}
                onCheckedChange={(on) => (on ? scope.onKeep() : scope.onRelease())}
                data-testid="case-keep-toggle"
              >
                <span className="flex min-w-0 flex-col">
                  <span className="flex items-center gap-1.5">
                    Separate settings for this test
                    {scope.saving && <Loader2 className="size-3.5 animate-spin text-ink-3" aria-label="Saving" />}
                  </span>
                  <span className="text-xs font-normal text-ink-3">
                    Edits here change only the test, never the workflow.
                  </span>
                </span>
              </MenuCheckboxItem>
              <MenuSeparator />
            </>
          )}
          {empty && (
            <p className="px-4 py-2 text-sm text-ink-3">
              No test data yet. Add a test case, or run the flow once.
            </p>
          )}
          {own.length > 0 && (
            <>
              <p className="px-4 pb-1 pt-2 text-xs font-[750] text-ink-3">
                This flow's tests
              </p>
              {own.map((testCase) => (
                <MenuItem key={testCase.id} onSelect={() => choose(testCase)}>
                  <CaseDot testCase={testCase} />
                  <span className="truncate">{testCase.name || 'Untitled case'}</span>
                  {testCase.source === 'synthetic' && (
                    <span className="ml-auto text-xs text-ink-3">synthetic</span>
                  )}
                  {(testCase.issues?.length ?? 0) > 0 ? (
                    <span className="ml-auto text-xs text-danger-ink">doesn’t fit</span>
                  ) : (
                    (testCase.stale?.length ?? 0) > 0 && (
                      <span className="ml-auto text-xs text-warn-ink">stale</span>
                    )
                  )}
                </MenuItem>
              ))}
              <MenuSeparator />
            </>
          )}
          {gatePayloads.length > 0 && (
            <>
              <p className="px-4 pb-1 pt-2 text-xs font-[750] text-ink-3">
                Payloads from other suites
              </p>
              {gatePayloads.map(({ suite, testCase, payload }) => (
                <MenuItem
                  key={`${suite}:${testCase.id}`}
                  onSelect={() => openDraft(false, payload)}
                  title="Copy this payload into a new test case of this flow"
                >
                  <span className="truncate">
                    {testCase.name || 'Case'} · <span className="text-ink-3">{suite}</span>
                  </span>
                  <span className="ml-auto text-xs text-ink-3">copy</span>
                </MenuItem>
              ))}
              <MenuSeparator />
            </>
          )}
          <MenuItem icon={<Plus className="h-4 w-4" />} onSelect={() => openDraft(false)}>
            New test case…
          </MenuItem>
          <MenuItem icon={<Sparkles className="h-4 w-4" />} onSelect={() => openDraft(true)}>
            Generate from the trigger's schema
          </MenuItem>
          <MenuItem
            icon={<Sparkles className="h-4 w-4" />}
            disabled={generate.isPending}
            onSelect={() => {
              const base =
                (selectedCase && payloadOf(selectedCase)) ??
                (exampleFromSchema(
                  (triggerSchema ?? { type: 'object' }) as Parameters<typeof exampleFromSchema>[0],
                ) as Record<string, unknown>);
              generate.mutate(base ?? {});
            }}
          >
            Generate edge cases (empty, missing, null, unicode, long)
          </MenuItem>
          {selection.kind !== 'none' && (
            <>
              <MenuSeparator />
              <MenuItem onSelect={clear}>Stop testing with this</MenuItem>
            </>
          )}
          {ownSuiteId && (
            <>
              <MenuSeparator />
              <MenuItem
                icon={<ListChecks className="h-4 w-4" />}
                onSelect={() => navigate(`/evals/${ownSuiteId}`)}
                data-testid="manage-tests"
              >
                Manage tests…
              </MenuItem>
            </>
          )}
        </MenuContent>
      </Menu>
      {selectedCase && (selectedCase.issues?.length ?? 0) > 0 && !unfit && (
        <button
          type="button"
          className="text-xs font-medium text-danger-ink hover:underline"
          onClick={() => setUnfit(selectedCase.id)}
          data-testid="test-with-unfit"
        >
          {issuesBadge(selectedCase.issues ?? [])}
        </button>
      )}
      {unfitCase &&
        createPortal(
          <Modal
            isOpen
            onClose={() => setUnfit(null)}
            title={`“${unfitCase.name || 'Test case'}” doesn’t fit the workflow`}
            description="Fix it before testing with it: Run won’t start with this test case until then."
            footer={
              <div className="flex items-center justify-end gap-2">
                <Button variant="ghost" onClick={() => setUnfit(null)}>
                  Close
                </Button>
                <Button
                  variant="ghost"
                  onClick={() => {
                    setEditing(unfitCase.id);
                    setUnfit(null);
                  }}
                >
                  Fix in test case
                </Button>
                <Button
                  onClick={() => fixCase.mutate(unfitCase)}
                  disabled={fixCase.isPending || !(unfitCase.issues ?? []).every((issue) => issue.fix)}
                >
                  Apply all fixes
                </Button>
              </div>
            }
          >
            <CaseIssuesNotice issues={unfitCase.issues ?? []} />
          </Modal>,
          document.body,
        )}
      {editingCase &&
        ownSuiteId &&
        createPortal(
          <FlowCaseEditor
            flowId={flowId}
            suiteId={ownSuiteId}
            testCase={editingCase}
            onClose={() => setEditing(null)}
          />,
          document.body,
        )}
      <Modal
        isOpen={draft !== null}
        onClose={() => setDraft(null)}
        title={draft?.synthetic ? 'New synthetic test case' : 'New test case'}
        description="The trigger's payload for this case. It is saved to this flow's own tests."
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDraft(null)}>
              Cancel
            </Button>
            <Button onClick={saveDraft} disabled={create.isPending}>
              Save test case
            </Button>
          </div>
        }
      >
        {draft && (
          <div className="flex flex-col gap-3">
            <Input
              aria-label="Name"
              placeholder="Name, e.g. Customer has no email"
              value={draft.name}
              onChange={(event) => setDraft({ ...draft, name: event.target.value })}
            />
            <Textarea
              aria-label="Payload (JSON)"
              rows={10}
              className="font-mono text-xs"
              value={draft.json}
              onChange={(event) => setDraft({ ...draft, json: event.target.value })}
            />
            {draft.synthetic && (
              <p className="text-xs text-ink-3">Synthetic: generated, not captured from a real event.</p>
            )}
            {draftError && <p className="text-sm text-danger-ink">{draftError}</p>}
          </div>
        )}
      </Modal>
    </>
  );
}
