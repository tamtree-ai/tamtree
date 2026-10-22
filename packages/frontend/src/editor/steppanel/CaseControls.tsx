/**
 * Step Workbench 5.1/5.2 (D12, Q5): the Output pane's case controls.
 *
 * - **Pin output** — the one control for reusing an output, so an expensive
 *   LLM or tool call is not repeated while testing. With a test case
 *   selected it writes that case's `fixture.mocks`; without one it writes the
 *   draft's pin (moved into a Default case by 6.2). Shows what the pin saves
 *   and, once pinned, a **Pinned** chip with Unpin.
 * - **Save as test case / Update "<case>"** — from the attempt on screen (or
 *   the run open in the editor). Always into the flow's own suite. The
 *   suggested checks come back unsaved and the author keeps the ones they want.
 *   A new case is named after its step, result and time, and the Saved dialog
 *   lets the author rename it (flow-test-management T2).
 * - **Add expectation** — a small rule builder over the step-level checks,
 *   including checks on what the step sent.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown, Pin, Save } from 'lucide-react';
import { useState } from 'react';

import {
  Button,
  Checkbox,
  Input,
  Menu,
  MenuContent,
  MenuItem,
  MenuTrigger,
  Modal,
  Textarea,
} from '../../components/ui';
import {
  type EvalAssertion,
  type FlowCase,
  type SeededCase,
  getFlowSuites,
  saveFlowCaseFromAttempt,
  saveFlowCaseFromRun,
  updateEvalCase,
} from '../../lib/evals';
import { flowSuitesKey } from '../TestWithMenu';
import type { PinnedItem } from '../types';
import type { TestWithSelection } from '../use-test-with';
import type { Attempt } from './attempts';

type Ports = Record<string, Array<{ json: Record<string, unknown> }>>;

export interface CaseControlsProps {
  flowId: string;
  nodeId: string;
  selection: TestWithSelection;
  /** The attempt on screen, or none. */
  attempt?: Attempt;
  /** The run open in the editor, when the output on screen is from it. */
  runId?: string;
  /** The output on screen, by port. */
  ports: Ports;
  /** The draft's pin for this step (no case selected). */
  draftPin?: PinnedItem[];
  onDraftPinChange?: (items: PinnedItem[] | null) => void;
}

function firstPort(ports: Ports): { port: string; items: Array<Record<string, unknown>> } {
  const main = ports.main;
  if (main && main.length > 0) return { port: 'main', items: main };
  const entry = Object.entries(ports).find(([, items]) => items.length > 0);
  return entry ? { port: entry[0], items: entry[1] } : { port: 'main', items: [] };
}

/** A new case's name: its step, how the attempt ended and when, so repeated
 *  saves of one step don't read as identical rows. */
export function newCaseName(nodeId: string, outcome: string, now: Date = new Date()): string {
  const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return `${nodeId} · ${outcome} · ${time}`;
}

export function CaseControls({
  flowId,
  nodeId,
  selection,
  attempt,
  runId,
  ports,
  draftPin,
  onDraftPinChange,
}: CaseControlsProps) {
  const queryClient = useQueryClient();
  const suites = useQuery({ queryKey: flowSuitesKey(flowId), queryFn: () => getFlowSuites(flowId) });
  const selectedCase: FlowCase | undefined =
    selection.kind === 'case'
      ? suites.data?.own?.cases.find((testCase) => testCase.id === selection.caseId)
      : undefined;
  const refresh = () => queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });

  // -- Pin output (D12) ------------------------------------------------------
  const caseMock = selectedCase?.fixture?.mocks?.[nodeId];
  const pinned = selectedCase ? Boolean(caseMock) : Boolean(draftPin?.length);
  const [editing, setEditing] = useState<string | null>(null);
  const [pinError, setPinError] = useState<string | null>(null);

  const writePin = useMutation({
    mutationFn: async (next: { port: string; items: Array<Record<string, unknown>> } | null) => {
      if (selectedCase?.fixture) {
        const mocks = { ...(selectedCase.fixture.mocks ?? {}) };
        if (next) mocks[nodeId] = next;
        else delete mocks[nodeId];
        await updateEvalCase(selectedCase.suite_id, selectedCase.id, {
          fixture: { ...selectedCase.fixture, mocks },
        });
        await refresh();
        return;
      }
      onDraftPinChange?.(next ? (next.items as unknown as PinnedItem[]) : null);
    },
    onError: (error: unknown) =>
      setPinError(error instanceof Error ? error.message : 'Could not pin the output'),
  });

  const pinFrom = (source: Ports) => writePin.mutate(firstPort(source));
  const saving =
    attempt && (attempt.result.cost_usd || attempt.result.duration_ms >= 500)
      ? `Reuses this output instead of running the step: about ${
          attempt.result.cost_usd ? `$${attempt.result.cost_usd.toFixed(4)} and ` : ''
        }${(attempt.result.duration_ms / 1000).toFixed(1)} s a test`
      : null;

  // -- Save as test case / Update (5.2) --------------------------------------
  const [seeded, setSeeded] = useState<SeededCase | null>(null);
  const [keep, setKeep] = useState<boolean[]>([]);
  const [caseName, setCaseName] = useState('');
  const [saveError, setSaveError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: (options: { update: boolean }) => {
      const caseId = options.update ? selectedCase?.id : undefined;
      if (attempt) {
        return saveFlowCaseFromAttempt(flowId, {
          node_id: nodeId,
          output: attempt.result.ports,
          sent: attempt.result.sent,
          status: attempt.result.status,
          ...(attempt.inputs ? { inputs: attempt.inputs } : {}),
          suggest_checks: true,
          ...(caseId ? { case_id: caseId } : { name: newCaseName(nodeId, attempt.result.status) }),
        });
      }
      return saveFlowCaseFromRun(flowId, runId!, {
        scope: { kind: 'step', node: nodeId },
        suggest_checks: true,
        ...(caseId ? { case_id: caseId } : { name: newCaseName(nodeId, 'from run') }),
      });
    },
    onSuccess: async (result) => {
      setSaveError(null);
      setSeeded(result);
      setCaseName(result.name);
      setKeep(result.suggested_checks.map(() => true));
      await refresh();
    },
    onError: (error: unknown) =>
      setSaveError(error instanceof Error ? error.message : 'Could not save the test case'),
  });

  const confirmChecks = useMutation({
    mutationFn: async (withChecks: boolean) => {
      if (!seeded) return;
      const name = caseName.trim();
      const renamed = name !== '' && name !== seeded.name;
      if (!withChecks && !renamed) return;
      const chosen = seeded.suggested_checks.filter((_, index) => keep[index]);
      const others = seeded.assertions.filter((assertion) => assertion.step !== nodeId);
      await updateEvalCase(seeded.suite_id, seeded.id, {
        ...(withChecks ? { assertions: [...others, ...chosen] } : {}),
        ...(renamed ? { name } : {}),
      });
      await refresh();
    },
    onSuccess: () => setSeeded(null),
  });

  // -- Add expectation (5.1) -------------------------------------------------
  const [rule, setRule] = useState<{ type: string; path: string; value: string } | null>(null);
  const addRule = useMutation({
    mutationFn: async () => {
      if (!selectedCase || !rule) return;
      let value: unknown = rule.value;
      try {
        value = JSON.parse(rule.value);
      } catch {
        // a plain string
      }
      const assertion = (
        rule.type === 'step_status'
          ? { type: 'step_status', step: nodeId, status: rule.value || 'succeeded' }
          : rule.type === 'item_count'
            ? { type: 'item_count', step: nodeId, eq: Number(rule.value) }
            : rule.type === 'error_matches'
              ? { type: 'error_matches', step: nodeId, pattern: rule.value }
              : rule.type === 'sent_equals'
                ? { type: 'equals', step: nodeId, source: 'sent', path: rule.path || undefined, value }
                : {
                    type: rule.type,
                    step: nodeId,
                    ...(rule.path ? { path: rule.path } : {}),
                    value: rule.type === 'contains' ? String(rule.value) : value,
                  }) as EvalAssertion;
      await updateEvalCase(selectedCase.suite_id, selectedCase.id, {
        assertions: [...selectedCase.assertions, assertion],
      });
      await refresh();
    },
    onSuccess: () => setRule(null),
  });

  const hasOutput = Object.keys(ports).length > 0;
  const canSave = Boolean(attempt) || (Boolean(runId) && hasOutput);

  return (
    <div className="flex flex-col gap-2" data-testid="case-controls">
      <div className="flex flex-wrap items-center gap-2">
        {canSave && (
          <span className="flex items-center">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => save.mutate({ update: Boolean(selectedCase) })}
              aria-label={selectedCase ? `Update "${selectedCase.name || 'case'}"` : undefined}
              title={selectedCase ? `Update the test case "${selectedCase.name || 'case'}" with this attempt` : undefined}
              disabled={save.isPending}
              data-testid="save-case"
            >
              <Save className="h-4 w-4" aria-hidden />
              {selectedCase ? 'Update case' : 'Save as test case'}
            </Button>
            {selectedCase && (
              <Menu>
                <MenuTrigger asChild>
                  <Button size="sm" variant="secondary" aria-label="More ways to save">
                    <ChevronDown className="h-3.5 w-3.5" aria-hidden />
                  </Button>
                </MenuTrigger>
                <MenuContent align="end">
                  <MenuItem onSelect={() => save.mutate({ update: false })}>Save as new case</MenuItem>
                </MenuContent>
              </Menu>
            )}
          </span>
        )}
        {pinned ? (
          <span className="flex items-center gap-1 rounded-full bg-brand-soft px-2 py-0.5 text-xs font-[650] text-brand-ink" data-testid="pinned-chip">
            <Pin className="h-3 w-3" aria-hidden /> Pinned
            <button
              type="button"
              className="ml-1 underline"
              onClick={() =>
                setEditing(JSON.stringify(caseMock?.items ?? draftPin ?? [], null, 2))
              }
            >
              Edit
            </button>
            <button type="button" className="underline" onClick={() => writePin.mutate(null)}>
              Unpin
            </button>
          </span>
        ) : (
          <Menu>
            <MenuTrigger asChild>
              <Button size="sm" variant="ghost" data-testid="pin-output" aria-label="Pin output" title="Pin output: reuse it instead of running the step">
                <Pin className="h-4 w-4" aria-hidden />
                Pin
                <ChevronDown className="h-3.5 w-3.5" aria-hidden />
              </Button>
            </MenuTrigger>
            <MenuContent align="end">
              {attempt && (
                <MenuItem onSelect={() => pinFrom(attempt.result.ports)}>This attempt's output</MenuItem>
              )}
              {!attempt && hasOutput && (
                <MenuItem onSelect={() => pinFrom(ports)}>The open run's output</MenuItem>
              )}
              <MenuItem
                onSelect={() =>
                  setEditing(JSON.stringify(firstPort(attempt?.result.ports ?? ports).items, null, 2))
                }
              >
                Type or edit it as JSON…
              </MenuItem>
            </MenuContent>
          </Menu>
        )}
        {selectedCase && (
          <Button
            size="sm"
            variant="ghost"
            title="Add expectation: a check this case asserts on the output"
            onClick={() => setRule({ type: 'equals', path: '', value: '' })}
          >
            Add check
          </Button>
        )}
      </div>
      {saving && !pinned && <p className="text-xs text-ink-3">{saving}</p>}
      {pinned && (
        <p className="text-xs text-ink-3">Pinned: tests reuse this output and the step won't run.</p>
      )}
      {(pinError || saveError) && <p className="text-xs text-danger-ink">{pinError ?? saveError}</p>}
      {rule && (
        <div className="flex flex-wrap items-center gap-2 rounded border border-line-2 p-2" data-testid="rule-builder">
          <select
            aria-label="Check"
            className="rounded border border-line-2 bg-surface px-2 py-1 text-xs"
            value={rule.type}
            onChange={(event) => setRule({ ...rule, type: event.target.value })}
          >
            <option value="equals">Output equals</option>
            <option value="contains">Output contains</option>
            <option value="sent_equals">Sent equals</option>
            <option value="item_count">Item count is</option>
            <option value="step_status">Step status is</option>
            <option value="error_matches">Fails with</option>
          </select>
          {['equals', 'contains', 'sent_equals'].includes(rule.type) && (
            <Input
              aria-label="Path"
              placeholder="path, e.g. customer.email"
              className="w-40"
              value={rule.path}
              onChange={(event) => setRule({ ...rule, path: event.target.value })}
            />
          )}
          <Input
            aria-label="Value"
            placeholder="value"
            className="w-40"
            value={rule.value}
            onChange={(event) => setRule({ ...rule, value: event.target.value })}
          />
          <Button size="sm" onClick={() => addRule.mutate()} disabled={addRule.isPending}>
            Add
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setRule(null)}>
            Cancel
          </Button>
        </div>
      )}
      <Modal
        isOpen={editing !== null}
        onClose={() => setEditing(null)}
        title="Pin output"
        description="The items this step outputs in tests, instead of running."
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button
              onClick={() => {
                try {
                  const items = JSON.parse(editing ?? '[]') as Array<Record<string, unknown>>;
                  writePin.mutate({ port: caseMock?.port ?? 'main', items });
                  setEditing(null);
                } catch {
                  setPinError('That is not valid JSON.');
                }
              }}
            >
              Pin
            </Button>
          </div>
        }
      >
        <Textarea
          aria-label="Pinned items (JSON)"
          rows={12}
          className="font-mono text-xs"
          value={editing ?? ''}
          onChange={(event) => setEditing(event.target.value)}
        />
      </Modal>
      <Modal
        isOpen={seeded !== null}
        onClose={() => setSeeded(null)}
        title={`Saved "${seeded?.name ?? ''}"`}
        description="Name it, and keep the checks you want on this step. Checks are not saved until you confirm."
        footer={
          <div className="flex justify-end gap-2">
            <Button
              variant="ghost"
              onClick={() => confirmChecks.mutate(false)}
              disabled={confirmChecks.isPending}
            >
              Keep no checks
            </Button>
            <Button onClick={() => confirmChecks.mutate(true)} disabled={confirmChecks.isPending}>
              Keep checked
            </Button>
          </div>
        }
      >
        <Input
          aria-label="Test case name"
          className="mb-3"
          value={caseName}
          onChange={(event) => setCaseName(event.target.value)}
          data-testid="saved-case-name"
        />
        <ul className="flex flex-col gap-1 text-sm" data-testid="suggested-checks">
          {seeded?.suggested_checks.map((check, index) => (
            <li key={index}>
              <Checkbox
                checked={keep[index] ?? false}
                onChange={(event) =>
                  setKeep(keep.map((value, i) => (i === index ? event.target.checked : value)))
                }
                label={
                <span className="font-mono text-xs">
                  {check.type}
                  {check.source === 'sent' ? ' · sent' : ''}
                  {check.path ? ` ${String(check.path)}` : ''}
                  {'value' in check ? ` = ${JSON.stringify(check.value)}` : ''}
                  {'eq' in check ? ` = ${String(check.eq)}` : ''}
                  {'status' in check ? ` ${String(check.status)}` : ''}
                  {'port' in check && check.type === 'branch_taken' ? ` ${String(check.port)}` : ''}
                </span>
                }
              />
            </li>
          ))}
        </ul>
      </Modal>
    </div>
  );
}
