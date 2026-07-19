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

interface ToastItem {
  id: number;
  message: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  toast: (message: string, variant?: ToastVariant) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const AUTO_DISMISS_MS = 4000;

const VARIANT = {
  success: { border: 'border-l-good', icon: CheckCircle2, iconColor: 'text-good-ink' },
  error: { border: 'border-l-critical', icon: XCircle, iconColor: 'text-critical-ink' },
  info: { border: 'border-l-running', icon: Info, iconColor: 'text-running-ink' },
} as const;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, variant: ToastVariant = 'info') => {
      const id = Date.now() + Math.random();
      setToasts((current) => [...current, { id, message, variant }]);
      window.setTimeout(() => dismiss(id), AUTO_DISMISS_MS);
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
              className={`pointer-events-auto flex min-w-[280px] max-w-[420px] items-center gap-3 rounded-[12px] border border-l-[3px] border-hairline-2 bg-surface px-4 py-3 shadow-card-lg animate-[toastIn_350ms_cubic-bezier(0.16,1,0.3,1)_forwards] ${meta.border}`}
            >
              <Icon className={`h-[18px] w-[18px] shrink-0 ${meta.iconColor}`} aria-hidden />
              <span className="flex-1 text-[13px] font-medium text-ink">{t.message}</span>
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
