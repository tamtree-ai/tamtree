/**
 * SlidePanel — right-side drawer (P2.1b Phase 4), absorbing the old drawer.tsx.
 * Closes on overlay click + Escape, locks body scroll while open. Default width
 * is --panel-w (600, 07-VERDICT-RESOLUTION §3.4); pass `width` (px) to override.
 */

import { X } from 'lucide-react';
import { useEffect, useId, useRef, type ReactNode } from 'react';

import { useFocusTrap } from '../../lib/focus-trap';
import { useBodyScrollLock } from '../../lib/scroll-lock';

export interface SlidePanelProps {
  isOpen: boolean;
  onClose: () => void;
  title: ReactNode;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  /** Panel width in px (defaults to --panel-w = 600). */
  width?: number;
}

export function SlidePanel({
  isOpen,
  onClose,
  title,
  subtitle,
  children,
  footer,
  width,
}: SlidePanelProps) {
  const titleId = useId();
  const restoreFocusRef = useRef<HTMLElement | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  useBodyScrollLock(isOpen);
  useFocusTrap(isOpen, panelRef);
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);
  // Return focus to whatever opened the panel when it closes.
  useEffect(() => {
    if (!isOpen) return;
    restoreFocusRef.current = document.activeElement as HTMLElement | null;
    return () => restoreFocusRef.current?.focus?.();
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/35 animate-[fadeIn_150ms_ease_forwards]"
      role="presentation"
      onClick={onClose}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal
        aria-labelledby={titleId}
        style={{ width: `min(${width ?? 'var(--panel-w)'}${width ? 'px' : ''}, 100vw)` }}
        className="absolute inset-y-0 right-0 flex flex-col bg-surface shadow-card-lg animate-[slideInRight_250ms_ease_forwards]"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-hairline px-8 py-6">
          <div className="min-w-0">
            <h2 id={titleId} className="text-[22px] font-bold text-ink">
              {title}
            </h2>
            {subtitle && (
              <div className="mt-1 flex gap-2 text-[13px] text-ink-3">{subtitle}</div>
            )}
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
        <div className="flex-1 overflow-y-auto px-8 py-6">{children}</div>
        {footer && (
          <div className="flex justify-end gap-4 border-t border-hairline px-8 py-4">{footer}</div>
        )}
      </div>
    </div>
  );
}
