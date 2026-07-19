/**
 * Flow-level settings (§17.10, P9.2) plus type conversion & guided composition
 * (crew-canvas Task 3.2). It holds:
 *   - the error-handler choice: which pipeline to run — with the error details —
 *     when a run of this flow fails (the handler starts with an Error Trigger);
 *   - an escape from a wrong pipeline-vs-crew choice (CV1): a **trivial** switch
 *     when the flow is still starter-shaped, or **guided composition** (build a
 *     new flow that runs this one as a part) when it carries real work.
 *
 * The conversion props are optional so the plain settings dialog (and its test)
 * work without them; the flow editor passes them to light up the section.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { fieldClass } from '../components/ui/input';
import { Modal } from '../components/ui/modal';
import { listFlows } from '../lib/flows';
import type { ConversionEligibility } from './conversion';
import type { FlowSettings } from './types';

type FlowKind = 'pipeline' | 'crew';

const KIND_LABEL: Record<FlowKind, string> = {
  pipeline: 'step-by-step pipeline',
  crew: 'AI crew',
};

export interface FlowConversion {
  flowType: FlowKind;
  eligibility: ConversionEligibility;
  /** Composition needs this flow published so the child can resolve it. */
  published: boolean;
  pending: boolean;
  /** Trivial switch to the opposite starter (only when `eligibility` trivial). */
  onChangeType: () => void;
  /** Build a new flow that runs this one as a part (only when `compose_only`). */
  onCompose: () => void;
}

export function FlowSettingsDialog({
  flowId,
  settings,
  onClose,
  onSave,
  conversion,
}: {
  flowId: string;
  settings: FlowSettings | undefined;
  onClose: () => void;
  onSave: (settings: FlowSettings) => void;
  conversion?: FlowConversion;
}) {
  const [errorFlowId, setErrorFlowId] = useState(settings?.error_flow_id ?? '');
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const handlers = (flows.data?.items ?? []).filter(
    (flow) => flow.flow_type === 'pipeline' && flow.id !== flowId,
  );

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Flow settings"
      description="What should happen around a run of this flow."
      maxWidth={480}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" onClick={() => onSave({ error_flow_id: errorFlowId || null })}>
            Save
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <label
            className="mb-1.5 block text-[12.5px] font-semibold text-ink-2"
            htmlFor="error-flow"
          >
            If this flow fails
          </label>
          <select
            id="error-flow"
            className={fieldClass}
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

        {conversion && <ConversionSection conversion={conversion} />}
      </div>
    </Modal>
  );
}

const article = (noun: string) => (/^[aeiou]/i.test(noun) ? 'an' : 'a');

function ConversionSection({ conversion }: { conversion: FlowConversion }) {
  const { flowType, eligibility, published, pending, onChangeType, onCompose } = conversion;
  const otherType: FlowKind = flowType === 'crew' ? 'pipeline' : 'crew';

  return (
    <div className="border-t border-hairline pt-4">
      <p className="mb-1.5 text-[12.5px] font-semibold text-ink-2">Type</p>

      {eligibility === 'trivial' ? (
        <div className="rounded border border-hairline bg-surface-2 p-3">
          <p className="text-[12.5px] leading-snug text-ink-2">
            This {KIND_LABEL[flowType]} is still empty. You can switch it to{' '}
            {article(KIND_LABEL[otherType])} {KIND_LABEL[otherType]} and start fresh on the canvas.
          </p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-2.5"
            disabled={pending}
            onClick={onChangeType}
          >
            {pending ? 'Switching…' : `Change to ${KIND_LABEL[otherType]}`}
          </Button>
        </div>
      ) : flowType === 'crew' ? (
        <ComposeCard
          title="Use this crew from a pipeline"
          blurb="Create a new pipeline that runs this crew as one step. This crew stays exactly as it is."
          published={published}
          publishNote="Publish this crew first so the new pipeline can run it."
          buttonLabel="Create pipeline"
          pending={pending}
          onCompose={onCompose}
        />
      ) : (
        <ComposeCard
          title="Use this pipeline from a crew"
          blurb="Create a new crew whose lead can run this pipeline as a tool. This pipeline stays exactly as it is."
          published={published}
          publishNote="Publish this pipeline first so the crew can run it."
          buttonLabel="Create crew"
          pending={pending}
          onCompose={onCompose}
        />
      )}
    </div>
  );
}

function ComposeCard({
  title,
  blurb,
  published,
  publishNote,
  buttonLabel,
  pending,
  onCompose,
}: {
  title: string;
  blurb: string;
  published: boolean;
  publishNote: string;
  buttonLabel: string;
  pending: boolean;
  onCompose: () => void;
}) {
  return (
    <div className="rounded border border-hairline bg-surface-2 p-3">
      <p className="text-[13px] font-semibold text-ink">{title}</p>
      <p className="mt-1 text-[12.5px] leading-snug text-ink-3">{blurb}</p>
      {!published && <p className="mt-1.5 text-[12px] text-warning-ink">{publishNote}</p>}
      <Button
        variant="secondary"
        size="sm"
        className="mt-2.5"
        disabled={pending || !published}
        onClick={onCompose}
      >
        {pending ? 'Creating…' : buttonLabel}
      </Button>
    </div>
  );
}
