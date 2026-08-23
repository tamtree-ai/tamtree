/**
 * **Stop this run?** — the confirm, in one place.
 *
 * Two surfaces can stop a run: `/runs/:id` and the editor, whose Stop reaches
 * runs this session did not start (A7/D6). Both asked the same question in the
 * same words, and both typed those words out — the editor's copy carrying a
 * comment saying it was deliberately the same sentence, which is the shape of a
 * duplication that has already been noticed and kept.
 *
 * What is actually shared is the **question and its consequences**: cancelling
 * is not undoable, and what a reader needs before confirming is that finished
 * steps keep their output. That is a fact about the engine, not about either
 * page, so it is stated here. What each caller keeps is its own mutation, its
 * own idea of when to close, and whether it has an error worth showing.
 */

import { ConfirmDialog } from '../ui';

export interface StopRunDialogProps {
  isOpen: boolean;
  /** The cancel request is in flight. */
  isStopping?: boolean;
  /**
   * The server's own words when it can be specific — a 409 here means the run
   * finished underneath the request, which is worth saying.
   *
   * Optional because a caller that closes the dialog on confirm has nowhere to
   * show one; `/runs/:id` keeps it open and does.
   */
  error?: string | null;
  onClose: () => void;
  onConfirm: () => void;
}

export function StopRunDialog({
  isOpen,
  isStopping,
  error = null,
  onClose,
  onConfirm,
}: StopRunDialogProps) {
  return (
    <ConfirmDialog
      isOpen={isOpen}
      title="Stop this run?"
      description="Temporal cancels it where it stands. Steps that already finished keep their output; nothing after this point runs."
      confirmLabel="Stop"
      danger
      isConfirming={isStopping}
      error={error}
      onClose={onClose}
      onConfirm={onConfirm}
    />
  );
}
