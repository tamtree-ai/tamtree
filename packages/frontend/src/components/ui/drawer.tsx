import { X } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';

/**
 * Lightweight right-side drawer panel (no external dialog dependency).
 * Used for detail/inspect panels that slide in from the right over a
 * backdrop; closes on backdrop click or Escape.
 */
export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title?: ReactNode;
  children: ReactNode;
  widthClass?: string;
}

export function Drawer({ open, onClose, title, children, widthClass }: DrawerProps) {
  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-black/30" onClick={onClose} />
      <div
        role="dialog"
        aria-modal="true"
        className={`relative ml-auto h-full w-full ${widthClass ?? 'max-w-md'} overflow-y-auto border-l border-hairline bg-surface shadow-card`}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="sticky top-0 flex items-center justify-between border-b border-hairline bg-surface px-5 py-3">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          <button type="button" aria-label="Close" onClick={onClose}>
            <X className="h-4 w-4 text-ink-3 hover:text-ink" />
          </button>
        </div>
        <div className="px-5 py-4">{children}</div>
      </div>
    </div>
  );
}
