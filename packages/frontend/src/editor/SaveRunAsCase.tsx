/**
 * flow-test-management R5: **Save as test case** from a run open in the
 * editor. A test case tests the whole flow, so it is saved from a whole run:
 * its trigger payload becomes the case's input, and the run's final output
 * comes back as suggested checks, one per field, which the author keeps or
 * drops. The new case appears in Test with; it isn't selected, because
 * choosing a case clears `?run=`, which would close the run on screen.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { FlaskConical } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button, Checkbox, Input, Modal } from '../components/ui';
import { assertionClause } from '../lib/eval-card';
import {
  type EvalAssertion,
  type SeededCase,
  flowSuitesKey,
  saveFlowCaseFromRun,
  updateEvalCase,
} from '../lib/evals';
import { shortRunId } from './use-editor-run';

export function SaveRunAsCase({ flowId, runId }: { flowId: string; runId: string }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [saved, setSaved] = useState<SeededCase | null>(null);
  const [keep, setKeep] = useState<boolean[]>([]);
  const [error, setError] = useState<string | null>(null);

  const refresh = () => queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });

  const save = useMutation({
    mutationFn: () =>
      saveFlowCaseFromRun(flowId, runId, {
        name: name.trim() || `Run #${shortRunId(runId)}`,
        suggest_checks: true,
      }),
    onSuccess: async (result) => {
      setError(null);
      setSaved(result);
      setKeep(result.suggested_checks.map(() => true));
      await refresh();
    },
    onError: (failure: unknown) =>
      setError(failure instanceof Error ? failure.message : 'Couldn’t save the test case.'),
  });

  const keepChecks = useMutation({
    mutationFn: async () => {
      if (!saved) return;
      const chosen = saved.suggested_checks.filter((_, index) => keep[index]) as EvalAssertion[];
      if (chosen.length > 0) {
        await updateEvalCase(saved.suite_id, saved.id, {
          assertions: [...saved.assertions, ...chosen],
        });
      }
      await refresh();
    },
    onSuccess: () => close(),
  });

  const close = () => {
    setOpen(false);
    setSaved(null);
    setName('');
    setError(null);
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex items-center gap-1 rounded-btn px-2 py-0.5 text-xs font-semibold text-ink-2 hover:bg-surface-2"
        data-testid="save-run-as-case"
      >
        <FlaskConical className="h-3.5 w-3.5" aria-hidden />
        Save as test case
      </button>
      <Modal
        isOpen={open}
        onClose={close}
        title={saved ? `Saved “${saved.name}”` : 'Save this run as a test case'}
        description={
          saved
            ? 'What the run produced, as checks. Keep the ones that must stay true; they are not saved until you confirm.'
            : 'The case reruns the whole workflow with this run’s input. Its configuration and stubs can be set on the test case afterwards.'
        }
        footer={
          saved ? (
            <div className="flex items-center justify-end gap-2">
              <Link
                to={`/evals/${saved.suite_id}`}
                className="mr-auto text-sm font-medium text-ink-2 hover:underline"
              >
                Open the workflow’s tests
              </Link>
              <Button variant="ghost" onClick={close}>
                Keep no checks
              </Button>
              <Button onClick={() => keepChecks.mutate()} disabled={keepChecks.isPending}>
                Keep checked
              </Button>
            </div>
          ) : (
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={close}>
                Cancel
              </Button>
              <Button onClick={() => save.mutate()} disabled={save.isPending}>
                Save test case
              </Button>
            </div>
          )
        }
      >
        {saved ? (
          saved.suggested_checks.length === 0 ? (
            <p className="text-sm text-ink-3">
              The run’s output has no fields to check. Add checks on the test case.
            </p>
          ) : (
            <ul className="flex flex-col gap-1 text-sm" data-testid="suggested-checks">
              {saved.suggested_checks.map((check, index) => (
                <li key={index}>
                  <Checkbox
                    checked={keep[index] ?? false}
                    onChange={(event) =>
                      setKeep(keep.map((value, i) => (i === index ? event.target.checked : value)))
                    }
                    label={<span>{assertionClause(check as EvalAssertion)}</span>}
                  />
                </li>
              ))}
            </ul>
          )
        ) : (
          <div className="flex flex-col gap-2">
            <Input
              aria-label="Test case name"
              placeholder={`Run #${shortRunId(runId)}`}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            {error && <p className="text-sm text-danger-ink">{error}</p>}
          </div>
        )}
      </Modal>
    </>
  );
}
