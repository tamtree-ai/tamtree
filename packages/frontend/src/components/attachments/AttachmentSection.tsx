/**
 * One capability section on the agent page — tools, skills, or knowledge (Task
 * 1.3). Renders **only what is attached**, as rows, with the catalog behind an
 * "+ Add" button: the fix for AD1 (a flat checkbox list of every tool in the
 * workspace) and AD2 (what the agent has, buried in what it could have).
 *
 * Removal is local form state and takes effect on Save (IA3) — the copy says so
 * rather than implying an immediate write.
 */

import { Plus, type LucideIcon } from 'lucide-react';

import { Button } from '../ui/button';
import { RowAddButton, RowList } from '../ui/row-list';
import { Section } from '../ui/section';
import { AttachmentRow } from './AttachmentRow';
import type { AttachmentItem } from './attachment-items';

export interface AttachmentSectionProps {
  title: string;
  /** Plain-language subtitle for the card head, e.g. "what it's allowed to do". */
  hint?: string;
  anchorId?: string;
  /** Task 5.1 kept every caller on `compact` so nothing moved; task 5.6 flips
   *  the page surface to `page`, which swaps the small header "+ Add" ghost
   *  button for a `RowAddButton` footer row (C4) instead. */
  density?: 'page' | 'compact';
  items: AttachmentItem[];
  /** One sentence for the no-attachments state — say what that means, not "none". */
  empty: string;
  /** Label for the add control, e.g. "Add tool". */
  addLabel: string;
  onAdd: () => void;
  onRemove: (id: string) => void;
  /** Leading glyph per row; a function so a row can vary it by item. */
  icon?: (item: AttachmentItem) => React.ReactNode;
  /** Task 7.7: the section heading's own leading icon (distinct from `icon`
   *  above, which is per-row) — passed straight through to `Section`. */
  headingIcon?: LucideIcon;
  /** Rendered under the rows — a link out, a caveat, a groundedness note. */
  footnote?: React.ReactNode;
  /** Catalog size for the page-density `RowAddButton`. Omit when it isn't
   *  known in hand — `RowAddButton` never guesses one (task 5.2). */
  available?: number;
}

export function AttachmentSection({
  title,
  hint,
  anchorId,
  density = 'compact',
  items,
  empty,
  addLabel,
  onAdd,
  onRemove,
  icon,
  headingIcon,
  footnote,
  available,
}: AttachmentSectionProps) {
  if (density === 'page') {
    return (
      <Section
        title={title}
        icon={headingIcon}
        description={hint}
        count={items.length > 0 ? `· ${items.length} selected` : undefined}
        anchorId={anchorId}
        density="page"
        footnote={footnote}
      >
        {items.length === 0 ? (
          <p className="px-4 py-3 text-[13px] text-ink-3">{empty}</p>
        ) : (
          <RowList>
            {items.map((item) => (
              <AttachmentRow
                key={item.id}
                item={item}
                icon={icon?.(item)}
                onRemove={onRemove}
                density="page"
              />
            ))}
          </RowList>
        )}
        <RowAddButton label={addLabel} onClick={onAdd} available={available} />
      </Section>
    );
  }

  return (
    <Section
      title={title}
      icon={headingIcon}
      description={hint}
      anchorId={anchorId}
      density="compact"
    >
      <div className="-mt-1 mb-2 flex items-center justify-between gap-3">
        <span className="text-[12px] text-ink-3">
          {items.length === 0
            ? 'Nothing attached'
            : `${items.length} attached`}
        </span>
        <Button variant="ghost" size="sm" onClick={onAdd} icon={<Plus className="h-3.5 w-3.5" />}>
          {addLabel}
        </Button>
      </div>
      {items.length === 0 ? (
        <p className="text-[13px] text-ink-3">{empty}</p>
      ) : (
        <div className="flex flex-col">
          {items.map((item) => (
            <AttachmentRow key={item.id} item={item} icon={icon?.(item)} onRemove={onRemove} />
          ))}
        </div>
      )}
      {footnote && <div className="mt-3 text-[12px] text-ink-3">{footnote}</div>}
    </Section>
  );
}
