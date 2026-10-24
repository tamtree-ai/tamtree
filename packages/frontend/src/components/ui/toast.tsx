/**
 * Toast — transient notifications (P2.1b Phase 4). Context + useToast() hook,
 * auto-dismiss after 4s. Variants map to the app's status tokens (D5:
 * good / critical / running), never the DS green/rose/blue.
 */

import { CheckCircle2, Info, X, XCircle } from 'lucide-react';
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

export type ToastVariant = 'success' | 'error' | 'info';

/** One button on the toast — "Undo" after a removal. Pressing it runs
 *  `onClick` and dismisses the toast. */
export interface ToastAction {
  label: string;
  onClick: () => void;
}

interface ToastItem {
  id: number;
  message: string;
  variant: ToastVariant;
  action?: ToastAction;
}

interface ToastContextValue {
  toast: (message: string, variant?: ToastVariant, options?: { action?: ToastAction }) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const AUTO_DISMISS_MS = 4000;
/** A toast with an action stays a little longer: it asks for a decision. */
const ACTION_DISMISS_MS = 6000;

const VARIANT = {
  success: { border: 'border-l-good', icon: CheckCircle2, iconColor: 'text-good-ink' },
  error: { border: 'border-l-danger', icon: XCircle, iconColor: 'text-danger-ink' },
  info: { border: 'border-l-running', icon: Info, iconColor: 'text-running-ink' },
} as const;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, variant: ToastVariant = 'info', options?: { action?: ToastAction }) => {
      const id = Date.now() + Math.random();
      const action = options?.action;
      setToasts((current) => [...current, { id, message, variant, action }]);
      window.setTimeout(() => dismiss(id), action ? ACTION_DISMISS_MS : AUTO_DISMISS_MS);
    },
    [dismiss],
  );

  const value = useMemo(() => ({ toast }), [toast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed top-4 right-4 z-[9999] flex flex-col gap-3">
        {toasts.map((t) => {
          const meta = VARIANT[t.variant];
          const Icon = meta.icon;
          return (
            <div
              key={t.id}
              role="status"
              className={`pointer-events-auto flex min-w-[280px] max-w-[420px] items-center gap-3 rounded-md border border-l-[3px] border-line-2 bg-surface px-4 py-3 shadow-pop animate-[toastIn_350ms_cubic-bezier(0.16,1,0.3,1)_forwards] ${meta.border}`}
            >
              <Icon className={`h-[18px] w-[18px] shrink-0 ${meta.iconColor}`} aria-hidden />
              <span className="flex-1 text-sm font-medium text-ink">{t.message}</span>
              {t.action && (
                <button
                  type="button"
                  className="shrink-0 text-sm font-semibold text-brand-ink hover:underline"
                  onClick={() => {
                    t.action?.onClick();
                    dismiss(t.id);
                  }}
                >
                  {t.action.label}
                </button>
              )}
              <button
                type="button"
                aria-label="Dismiss"
                className="shrink-0 text-ink-3 hover:text-ink"
                onClick={() => dismiss(t.id)}
              >
                <X className="h-[14px] w-[14px]" aria-hidden />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within a ToastProvider');
  return ctx;
}
