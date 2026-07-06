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
  onPublish: () => void;
  onToggleActive: (next: boolean) => void;
}

export function PublishControls({
  publishedVersion,
  isActive,
  publishPending,
  togglePending,
  onPublish,
  onToggleActive,
}: PublishControlsProps) {
  const published = publishedVersion > 0;
  return (
    <div className="flex items-center gap-3">
      <span
        className={`rounded-full px-2 py-0.5 text-[12px] font-semibold ${
          published ? 'bg-brand-soft text-brand-ink' : 'bg-surface-2 text-ink-3'
        }`}
        title={
          published
            ? `Version ${publishedVersion} is published`
            : 'Not published yet — publish to turn this workflow on'
        }
      >
        {published ? `v${publishedVersion}` : 'Draft'}
      </span>
      <label
        className="flex items-center gap-1.5 text-[12.5px] font-medium text-ink-3"
        title={published ? undefined : 'Publish this workflow before turning it on'}
      >
        Active
        <Switch
          checked={isActive}
          disabled={!published || togglePending}
          onCheckedChange={onToggleActive}
          aria-label="Active"
        />
      </label>
      <Button variant="soft" size="sm" onClick={onPublish} disabled={publishPending}>
        {publishPending ? 'Publishing…' : 'Publish'}
      </Button>
    </div>
  );
}
