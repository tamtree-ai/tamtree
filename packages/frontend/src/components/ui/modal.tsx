/**
 * Modal — the studio's centered dialog (P2.1b Phase 4), absorbing the old
 * dialog-shell.tsx. Closes on overlay click + Escape, locks body scroll while
 * open. Default max-width 560 (07-VERDICT-RESOLUTION §3.4); confirm-style
 * dialogs may pass a narrower `maxWidth`.
 */

import { X } from 'lucide-react';
import { useEffect, useRef, type ReactNode } from 'react';

import { useFocusTrap } from '../../lib/focus-trap';
import { useBodyScrollLock } from '../../lib/scroll-lock';
import { cn } from '../../lib/utils';

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  description?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
  /** Panel max-width in px (default 560). */
  maxWidth?: number;
  /** Override the default body padding (px-8 py-6) — e.g. for edge-to-edge content. */
  bodyClassName?: string;
}

export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer,
  maxWidth = 560,
  bodyClassName,
}: ModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  useBodyScrollLock(isOpen);
  useFocusTrap(isOpen, dialogRef);
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4 backdrop-blur-[4px] animate-[fadeIn_150ms_ease_forwards]"
      role="presentation"
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal
        aria-label={title}
        style={{ maxWidth }}
        className="max-h-[90vh] w-full overflow-y-auto rounded-[20px] border border-hairline bg-surface shadow-card-lg animate-[slideUp_350ms_cubic-bezier(0.16,1,0.3,1)_forwards]"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between px-8 pt-6">
          <div className="min-w-0">
            <h2 className="text-[22px] font-bold text-ink">{title}</h2>
            {description && <p className="mt-2 text-[13px] text-ink-3">{description}</p>}
          </div>
          <button
            type="button"
            aria-label="Close"
            className="-mr-2 shrink-0 rounded-full p-2 text-ink-3 hover:bg-hover hover:text-ink"
            onClick={onClose}
          >
            <X className="h-5 w-5" aria-hidden />
          </button>
        </div>
        {children && <div className={cn('px-8 py-6', bodyClassName)}>{children}</div>}
        {footer && (
          <div className="flex justify-end gap-3 border-t border-hairline px-8 py-5">{footer}</div>
        )}
      </div>
    </div>
  );
}
