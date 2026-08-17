/**
 * B2 — what the Composer would change about *this* step, in the panel where
 * that step is configured.
 *
 * A change row on the build card says "Edit Parse feed · limit and url". That
 * is the right amount to say in a list. It is not enough to decide with: the
 * question a person actually has is "what would `limit` become", and the answer
 * is two values side by side. Clicking the row selects the step, and this is
 * what is waiting when it does.
 *
 * **Read-only on purpose.** The fields below it still edit the *document*, not
 * the proposal, and the proposal is decided in one place (its card in the
 * Composer). An editable before/after would be a second, partial way to accept
 * half a turn — which is a different feature, and one that needs the wire to
 * carry a real patch before it means anything.
 */

import { Sparkles } from 'lucide-react';

import type { NodeEdit } from '../composer/proposal';
import { StepCard } from './StepCard';

/** A param value as one line. Long strings and whole objects are cut rather
 *  than wrapped: this card is a comparison, and two ten-line JSON blobs stop
 *  being comparable at a glance — the step's own field below shows the value in
 *  full once the proposal is applied. */
function preview(value: unknown): string {
  if (value === undefined) return '—';
  if (value === null) return 'null';
  if (typeof value === 'string') return value.trim() === '' ? '""' : value;
  const text = typeof value === 'object' ? JSON.stringify(value) : String(value);
  return text.length > 120 ? `${text.slice(0, 119)}…` : text;
}

function Row({ label, before, after }: { label: string; before: unknown; after: unknown }) {
  return (
    <div className="flex flex-col gap-1 border-t border-line py-2 first:border-t-0 first:pt-0">
      <span className="text-xs font-semibold text-ink-2">{label}</span>
      <div className="flex flex-col gap-1">
        {/* Not a two-column grid: the inspector is a narrow dock, and a value
            in a 160px column is a value nobody can read. Stacked, the two are
            still one above the other and each gets the full width. */}
        <span className="truncate rounded-sm bg-surface-2 px-1.5 py-0.5 text-xs text-ink-3 line-through">
          {preview(before)}
        </span>
        <span className="truncate rounded-sm bg-brand-soft px-1.5 py-0.5 text-xs font-medium text-brand-ink">
          {preview(after)}
        </span>
      </div>
    </div>
  );
}

export function ProposedEditCard({ edit }: { edit: NodeEdit }) {
  const rows: { key: string; label: string; before: unknown; after: unknown }[] = [];
  if (edit.retyped) {
    rows.push({ key: '__type', label: 'Step type', before: edit.before.type, after: edit.after.type });
  }
  if (edit.renamed) {
    rows.push({
      key: '__name',
      label: 'Name',
      before: edit.before.params?.name,
      after: edit.after.params?.name,
    });
  }
  for (const key of edit.changedParams) {
    rows.push({ key, label: key, before: edit.before.params?.[key], after: edit.after.params?.[key] });
  }
  if (edit.noteChanged) {
    rows.push({ key: '__note', label: 'Note', before: edit.before.note, after: edit.after.note });
  }

  return (
    <StepCard
      title="The Composer would change this step"
      icon={Sparkles}
      description="Decide on it in the Composer — nothing here has changed yet."
      accessory={
        <span className="rounded-full bg-brand-soft px-1.5 py-px text-xs font-bold text-brand-ink">
          {rows.length === 1 ? '1 change' : `${rows.length} changes`}
        </span>
      }
    >
      <div data-testid="proposed-edit" className="flex flex-col">
        {rows.map((row) => (
          <Row key={row.key} label={row.label} before={row.before} after={row.after} />
        ))}
      </div>
    </StepCard>
  );
}
