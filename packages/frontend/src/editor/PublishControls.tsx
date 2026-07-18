/**
 * PublishControls — the editor top bar's WS1 lifecycle cluster (P3.1):
 * publish state chip ("Draft" until the first publish, then the version),
 * the Publish button, and the Active toggle. Draft-only workflows cannot
 * be turned on (§6.2: triggers always run the published version), so the
 * toggle stays disabled until the first publish.
 */

import { Button } from '../components/ui/button';
import { Switch } from '../components/ui/switch';

export interface PublishControlsProps {
  publishedVersion: number;
  isActive: boolean;
  publishPending: boolean;
  togglePending: boolean;
  /** P7.5 promotion-gate state of the latest version. */
  publishStatus?: 'idle' | 'pending_gate' | 'blocked';
  /** Task 1.2: when set, Publish is disabled — the draft has crew lint errors
   *  (dead step, no lead, second lead). The reason is shown as the button title. */
  publishBlockedReason?: string | null;
  onPublish: () => void;
  onToggleActive: (next: boolean) => void;
}

export function PublishControls({
  publishedVersion,
  isActive,
  publishPending,
  togglePending,
  publishStatus = 'idle',
  publishBlockedReason,
  onPublish,
  onToggleActive,
}: PublishControlsProps) {
  const published = publishedVersion > 0;
  const gating = publishStatus === 'pending_gate';
  const blocked = publishStatus === 'blocked';
  const lintBlocked = Boolean(publishBlockedReason);

  let chip: { text: string; className: string; title: string };
  if (gating) {
    chip = {
      text: 'Gate running…',
      className: 'bg-warning-soft text-warning-ink',
      title: 'A promotion gate is running its eval suites before this version publishes',
    };
  } else if (blocked) {
    chip = {
      text: 'Gate blocked',
      className: 'bg-critical-soft text-critical-ink',
      title: 'The last publish did not meet its eval-gate threshold and was not activated',
    };
  } else if (published) {
    chip = {
      text: `v${publishedVersion}`,
      className: 'bg-brand-soft text-brand-ink',
      title: `Version ${publishedVersion} is published`,
    };
  } else {
    chip = {
      text: 'Draft',
      className: 'bg-surface-2 text-ink-3',
      title: 'Not published yet — publish to turn this workflow on',
    };
  }

  return (
    <div className="flex items-center gap-3">
      <span
        className={`rounded-full px-2 py-0.5 text-[12px] font-semibold ${chip.className}`}
        title={chip.title}
      >
        {chip.text}
      </span>
      <label
        className="flex items-center gap-1.5 text-[12.5px] font-medium text-ink-3"
        title={published ? undefined : 'Publish this workflow before turning it on'}
      >
        Active
        <Switch
          checked={isActive}
          disabled={!published || togglePending || gating}
          onCheckedChange={onToggleActive}
          aria-label="Active"
        />
      </label>
      <span title={publishBlockedReason ?? undefined}>
        <Button
          variant="soft"
          size="sm"
          onClick={onPublish}
          disabled={publishPending || gating || lintBlocked}
        >
          {publishPending ? 'Publishing…' : gating ? 'Gating…' : 'Publish'}
        </Button>
      </span>
    </div>
  );
}
