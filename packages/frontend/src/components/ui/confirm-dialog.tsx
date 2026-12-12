/**
 * ConfirmDialog — a `Modal`-backed confirm/destructive-confirm dialog (task
 * 3.1's restore confirm, task 3.3's delete confirm). No app code hand-rolls
 * `window.confirm` for anything with real copy or a typed-confirmation
 * requirement; plain unconfirmed actions can still use `window.confirm`
 * (unchanged elsewhere, e.g. the page's own unsaved-changes guard).
 *
 * `requireTypedConfirmation`, when set, disables Confirm until the input
 * matches it exactly (task 3.3: "This agent is used by 2 crews — those
 * crews will fail to resolve it," typed-name confirm).
 */

import { useEffect, useId, useState } from 'react';

import { Button } from './button';
import { Modal } from './modal';

export interface ConfirmDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  isConfirming?: boolean;
  /** The confirm button is off (nothing to confirm yet, or it cannot be done)
   *  while Cancel stays available — unlike `isConfirming`, which is "busy". */
  confirmDisabled?: boolean;
  error?: string | null;
  requireTypedConfirmation?: string;
}

export function ConfirmDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  children,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  danger = false,
  isConfirming = false,
  confirmDisabled = false,
  error,
  requireTypedConfirmation,
}: ConfirmDialogProps) {
  const inputId = useId();
  const [typed, setTyped] = useState('');
  useEffect(() => {
    if (isOpen) setTyped('');
  }, [isOpen]);

  const typedOk = !requireTypedConfirmation || typed === requireTypedConfirmation;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={title} description={description} maxWidth={440}>
      <div className="flex flex-col gap-4">
        {children}
        {requireTypedConfirmation && (
          <div className="flex flex-col gap-1.5">
            <label htmlFor={inputId} className="text-sm text-ink-2">
              Type <span className="font-semibold text-ink">{requireTypedConfirmation}</span> to
              confirm
            </label>
            <input
              id={inputId}
              autoFocus
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              className="rounded border border-line bg-surface px-3 py-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
            />
          </div>
        )}
        {error && <p className="text-sm text-danger-ink">{error}</p>}
        <div className="flex justify-end gap-3 pt-1">
          <Button variant="ghost" onClick={onClose} disabled={isConfirming}>
            {cancelLabel}
          </Button>
          <Button
            variant={danger ? 'danger' : 'primary'}
            onClick={onConfirm}
            disabled={isConfirming || confirmDisabled || !typedOk}
          >
            {isConfirming ? 'Working…' : confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
