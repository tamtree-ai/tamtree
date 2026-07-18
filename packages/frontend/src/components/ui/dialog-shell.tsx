import type { ReactNode } from 'react';

/** Shared input/textarea/select styling for dialog forms — the DS field
 *  recipe, kept byte-identical with the Input primitive. */
export const FIELD_CLASS =
  'w-full rounded-[10px] border border-hairline-2 bg-nested px-4 py-2.5 text-[14px] text-ink placeholder:text-ink-3 transition-all focus:border-brand focus:bg-surface focus:shadow-[0_0_0_3px_var(--brand-glow)] focus:outline-none disabled:opacity-55 disabled:cursor-not-allowed';

/** The studio's lightweight modal: overlay + card, closed by the overlay or ✕. */
export function DialogShell({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
      role="presentation"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-label={title}
        className="w-full max-w-lg rounded border border-hairline bg-surface shadow-card"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-hairline px-5 py-4">
          <div>
            <h2 className="text-[15px] font-semibold text-ink">{title}</h2>
            <p className="mt-0.5 text-[13px] text-ink-3">{subtitle}</p>
          </div>
          <button
            type="button"
            className="text-ink-3 hover:text-ink"
            aria-label="Close"
            onClick={onClose}
          >
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
