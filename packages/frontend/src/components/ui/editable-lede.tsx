/**
 * A detail page's description, click-to-edit inline (D-AI11) — never a
 * modal. A local draft, so keystrokes don't dirty the page's form until the
 * field commits (blur or Enter); Escape reverts without touching it at all.
 *
 * Lifted from the agent page when the knowledge base page became the second
 * to need it (knowledge indexing 4.8): one control, not two copies.
 */

import { useEffect, useState } from 'react';

export function EditableLede({
  value,
  onChange,
  placeholder,
  label = 'Description',
}: {
  value: string;
  onChange: (value: string) => void;
  /** What the description is for, shown while editing an empty one. */
  placeholder: string;
  label?: string;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);

  useEffect(() => {
    if (!editing) setDraft(value);
  }, [value, editing]);

  const commit = () => {
    onChange(draft.trim());
    setEditing(false);
  };

  if (editing) {
    return (
      <input
        autoFocus
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            commit();
          }
          if (e.key === 'Escape') {
            setDraft(value);
            setEditing(false);
          }
        }}
        placeholder={placeholder}
        aria-label={label}
        className="w-full max-w-[640px] rounded border border-line bg-surface px-2 py-1 text-lg text-ink-2 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
      />
    );
  }

  return (
    <button
      type="button"
      onClick={() => setEditing(true)}
      className="-mx-2 -my-1 rounded px-2 py-1 text-left hover:bg-hover focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
    >
      {value || <span className="text-ink-3 italic">Add a description…</span>}
    </button>
  );
}
