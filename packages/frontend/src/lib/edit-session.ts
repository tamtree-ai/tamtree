/**
 * Version clarity C2b: this tab's edit session — the id the edit lock is held
 * under (planning `03-edit-lock.md`). One per page load, so a second tab of
 * the same person is a second session, and a reload releases the old one on
 * `pagehide` and acquires anew. Never stored: a duplicated tab must not
 * inherit it.
 */

const fallbackId = () =>
  `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${Math.random().toString(36).slice(2)}`;

export const EDIT_SESSION_ID: string =
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : fallbackId();

export const EDIT_SESSION_HEADER = 'X-Tamtree-Edit-Session';

/** The header every draft write from the editor carries. */
export const editSessionHeaders = (): Record<string, string> => ({
  [EDIT_SESSION_HEADER]: EDIT_SESSION_ID,
});
