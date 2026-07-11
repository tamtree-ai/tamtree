/**
 * Flow-level settings (§17.10, P9.2). Today it holds one choice: which
 * pipeline flow to run — with the error details — when a run of this flow
 * fails. The handler starts with an Error Trigger node so it can read them.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { DialogShell, FIELD_CLASS } from '../components/ui/dialog-shell';
import { listFlows } from '../lib/flows';
import type { FlowSettings } from './types';

export function FlowSettingsDialog({
  flowId,
  settings,
  onClose,
  onSave,
}: {
  flowId: string;
  settings: FlowSettings | undefined;
  onClose: () => void;
  onSave: (settings: FlowSettings) => void;
}) {
  const [errorFlowId, setErrorFlowId] = useState(settings?.error_flow_id ?? '');
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const handlers = (flows.data?.items ?? []).filter(
    (flow) => flow.flow_type === 'pipeline' && flow.id !== flowId,
  );

  return (
    <DialogShell
      title="Flow settings"
      subtitle="What should happen around a run of this flow."
      onClose={onClose}
    >
      <div className="space-y-3 px-5 py-4">
        <div>
          <label
            className="mb-1.5 block text-[12.5px] font-semibold text-ink-2"
            htmlFor="error-flow"
          >
            If this flow fails
          </label>
          <select
            id="error-flow"
            className={FIELD_CLASS}
            value={errorFlowId}
            onChange={(event) => setErrorFlowId(event.target.value)}
          >
            <option value="">Do nothing</option>
            {handlers.map((flow) => (
              <option key={flow.id} value={flow.id}>
                {flow.name}
              </option>
            ))}
          </select>
          <p className="mt-1 text-[12px] text-ink-3">
            The chosen flow runs with the error details whenever a run of this flow fails. Add an
            Error Trigger node to it so it can read them.
          </p>
        </div>
      </div>
      <div className="flex items-center justify-end gap-2 border-t border-hairline px-5 py-3.5">
        <Button variant="ghost" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button size="sm" onClick={() => onSave({ error_flow_id: errorFlowId || null })}>
          Save
        </Button>
      </div>
    </DialogShell>
  );
}
