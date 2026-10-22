/**
 * /evals/:id for a flow's own suite (`kind = 'flow_tests'`): the test cases
 * the step workbench saved, shown as what they are — a trigger payload, the
 * steps the case pins, and the checks it makes — with the controls to manage
 * them (flow-test-management T3/T4).
 *
 * The conversation section beside it reads a case as "what a customer says";
 * a workflow case has no message, so that view showed only a name.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink, FlaskConical, Pencil, Pin, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  Input,
  Modal,
  RowAddButton,
  RowList,
  Section,
  Skeleton,
  Textarea,
  Tooltip,
} from '../components/ui';
import { assertionClause } from '../lib/eval-card';
import {
  type EvalSuite,
  type FlowCase,
  type FlowFixture,
  createFlowCase,
  deleteEvalCase,
  flowSuitesKey,
  getFlowSuites,
  updateEvalCase,
} from '../lib/evals';

const CASE_SOURCE: Record<string, string> = {
  attempt: 'saved from a test of one step',
  run: 'saved from a run',
  synthetic: 'generated',
  manual: 'written by hand',
};

/** The trigger payload as one line: the first item's JSON, and how many more. */
export function payloadLine(fixture: FlowFixture | null | undefined): string {
  const items = fixture?.trigger?.items ?? [];
  if (items.length === 0) return 'No trigger payload';
  const first = (items[0] as { json?: unknown }).json ?? items[0];
  const text = JSON.stringify(first);
  const more = items.length > 1 ? ` + ${items.length - 1} more` : '';
  return `${text.length > 140 ? `${text.slice(0, 139)}…` : text}${more}`;
}

/** The trigger items' `json`, as the payload editor shows them. */
function payloadJson(fixture: FlowFixture | null | undefined): string {
  const items = fixture?.trigger?.items ?? [];
  const values = items.map((item) => (item as { json?: unknown }).json ?? item);
  return JSON.stringify(values.length === 1 ? values[0] : values, null, 2);
}

function withPayload(fixture: FlowFixture | null | undefined, payload: unknown): FlowFixture {
  const values = Array.isArray(payload) ? payload : [payload];
  const base: FlowFixture = fixture ?? { v: 1, scope: { kind: 'flow' } };
  return {
    ...base,
    trigger: { ...(base.trigger ?? {}), items: values.map((json) => ({ json })) },
  };
}

function LastResult({ testCase }: { testCase: FlowCase }) {
  if (!testCase.last) return <Badge tone="neutral">Not run</Badge>;
  return testCase.last.passed ? (
    <Badge tone="good">Passed</Badge>
  ) : (
    <Tooltip content={testCase.last.first_failure ?? testCase.last.detail ?? 'Failed'}>
      <span>
        <Badge tone="danger">Failed</Badge>
      </span>
    </Tooltip>
  );
}

type Editing =
  | { kind: 'rename'; testCase: FlowCase; name: string }
  | { kind: 'payload'; testCase: FlowCase; json: string }
  | { kind: 'new'; name: string; json: string };

export function FlowCasesSection({ suite, flowId }: { suite: EvalSuite; flowId: string }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Editing | null>(null);
  const [editError, setEditError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<FlowCase | null>(null);

  const suites = useQuery({ queryKey: flowSuitesKey(flowId), queryFn: () => getFlowSuites(flowId) });
  const cases = suites.data?.own?.cases ?? [];

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });
    await queryClient.invalidateQueries({ queryKey: ['eval-suites'] });
  };

  const remove = useMutation({
    mutationFn: (caseId: string) => deleteEvalCase(suite.id, caseId),
    onSettled: refresh,
  });

  const save = useMutation({
    mutationFn: async (edit: Editing) => {
      if (edit.kind === 'rename') {
        return updateEvalCase(suite.id, edit.testCase.id, { name: edit.name.trim() });
      }
      const payload: unknown = JSON.parse(edit.json);
      if (edit.kind === 'payload') {
        return updateEvalCase(suite.id, edit.testCase.id, {
          fixture: withPayload(edit.testCase.fixture, payload),
        });
      }
      return createFlowCase(flowId, {
        name: edit.name.trim() || 'New test case',
        source: 'manual',
        fixture: withPayload(null, payload),
      });
    },
    onSuccess: async () => {
      setEditing(null);
      await refresh();
    },
    onError: (error: unknown) =>
      setEditError(
        error instanceof SyntaxError
          ? 'That is not valid JSON.'
          : error instanceof Error
            ? error.message
            : 'Couldn’t save the test case.',
      ),
  });

  const open = (edit: Editing) => {
    setEditError(null);
    setEditing(edit);
  };
  const newCase = () => open({ kind: 'new', name: '', json: '{}' });

  return (
    <Section
      density="page"
      icon={FlaskConical}
      title="Test cases"
      count={cases.length > 0 ? `· ${cases.length}` : undefined}
      description="Saved from this workflow's editor. Each case is a trigger payload, the steps it pins (they reuse a saved output instead of running), and the checks it makes."
    >
      {suites.isLoading && (
        <div className="flex flex-col gap-2 p-4">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
        </div>
      )}

      {suites.isError && (
        <p className="p-4 text-sm text-danger-ink">
          Couldn’t load this workflow’s test cases — refresh to try again.
        </p>
      )}

      {suites.data && cases.length === 0 && (
        <EmptyState
          className="border-0"
          title="No test cases yet."
          detail="Save one from a step's Output in the editor, or write a trigger payload here."
          action={
            <Button variant="secondary" onClick={newCase}>
              New test case
            </Button>
          }
        />
      )}

      {cases.length > 0 && (
        <RowList>
          {cases.map((testCase) => {
            const pins = Object.keys(testCase.fixture?.mocks ?? {});
            const scope = testCase.fixture?.scope;
            const label = testCase.name || 'Untitled case';
            return (
              <div
                key={testCase.id}
                className="flex items-start gap-3 border-b border-line px-4 py-3 last:border-0"
                data-testid="flow-case-row"
              >
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <div className="flex items-center gap-2">
                    <span className="truncate text-base font-medium text-ink">{label}</span>
                    <LastResult testCase={testCase} />
                    {(testCase.stale?.length ?? 0) > 0 && (
                      <Tooltip content={`The flow no longer has: ${testCase.stale!.join(', ')}`}>
                        <span>
                          <Badge tone="warn">Stale</Badge>
                        </span>
                      </Tooltip>
                    )}
                  </div>
                  <p className="text-xs text-ink-3">
                    {CASE_SOURCE[testCase.source] ?? testCase.source}
                    {scope?.kind === 'step' && scope.node ? ` · tests ${scope.node}` : ''}
                    {scope?.kind === 'from' && scope.node ? ` · runs from ${scope.node}` : ''}
                  </p>
                  <p className="truncate font-mono text-xs text-ink-2" title={payloadLine(testCase.fixture)}>
                    {payloadLine(testCase.fixture)}
                  </p>
                  {pins.length > 0 && (
                    <p className="flex flex-wrap items-center gap-1 text-xs text-ink-3">
                      <Pin size={12} aria-hidden /> Pins
                      {pins.map((step) => (
                        <span key={step} className="rounded bg-nested px-1.5 font-mono text-ink-2">
                          {step}
                        </span>
                      ))}
                    </p>
                  )}
                  <p className="truncate text-xs text-ink-3">
                    {testCase.assertions.map(assertionClause).join(' · ') || 'No checks'}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Tooltip content="Open in the editor with this test data">
                    <Link
                      to={`/flows/${flowId}/edit?case=${testCase.id}`}
                      aria-label={`Open ${label} in the editor`}
                      className="rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                    >
                      <ExternalLink size={15} aria-hidden />
                    </Link>
                  </Tooltip>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => open({ kind: 'rename', testCase, name: testCase.name })}
                  >
                    Rename
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={<Pencil size={14} aria-hidden />}
                    onClick={() =>
                      open({ kind: 'payload', testCase, json: payloadJson(testCase.fixture) })
                    }
                  >
                    Edit payload
                  </Button>
                  <Tooltip content={`Delete ${label}`}>
                    <Button
                      variant="icon"
                      size="sm"
                      aria-label={`Delete ${label}`}
                      icon={<Trash2 size={15} aria-hidden />}
                      className="text-danger-ink hover:bg-danger-soft hover:text-danger-ink"
                      disabled={remove.isPending}
                      onClick={() => setConfirming(testCase)}
                    />
                  </Tooltip>
                </div>
              </div>
            );
          })}
        </RowList>
      )}

      {cases.length > 0 && <RowAddButton label="New test case" onClick={newCase} />}

      <Modal
        isOpen={editing !== null}
        onClose={() => setEditing(null)}
        title={
          editing?.kind === 'rename'
            ? 'Rename test case'
            : editing?.kind === 'payload'
              ? `Trigger payload · ${editing.testCase.name || 'test case'}`
              : 'New test case'
        }
        description={
          editing?.kind === 'rename'
            ? undefined
            : 'What the trigger hands on when this case runs. One object, or a list for several items.'
        }
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button
              onClick={() => editing && save.mutate(editing)}
              disabled={save.isPending || (editing?.kind === 'rename' && !editing.name.trim())}
            >
              Save
            </Button>
          </div>
        }
      >
        {editing && (
          <div className="flex flex-col gap-3">
            {(editing.kind === 'rename' || editing.kind === 'new') && (
              <Input
                aria-label="Name"
                placeholder="Name, e.g. Customer has no email"
                value={editing.name}
                onChange={(event) => setEditing({ ...editing, name: event.target.value })}
              />
            )}
            {(editing.kind === 'payload' || editing.kind === 'new') && (
              <Textarea
                aria-label="Payload (JSON)"
                rows={12}
                className="font-mono text-xs"
                value={editing.json}
                onChange={(event) => setEditing({ ...editing, json: event.target.value })}
              />
            )}
            {editError && <p className="text-sm text-danger-ink">{editError}</p>}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={confirming !== null}
        onClose={() => setConfirming(null)}
        onConfirm={() => {
          if (confirming) remove.mutate(confirming.id);
          setConfirming(null);
        }}
        title={`Delete “${confirming?.name || 'this test case'}”?`}
        description="It leaves this workflow's tests and the editor's Test with menu. Past run results keep their record of it."
        confirmLabel="Delete"
        danger
        isConfirming={remove.isPending}
      />
    </Section>
  );
}
