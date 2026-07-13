// The visitor identity persisted across page loads (P8.2): a stable id per
// widget, stored in `localStorage` so a returning visitor keeps one `end_users`
// identity server-side — and therefore the crew's memory of them (P6.4). Some
// embed contexts block `localStorage` (private mode, sandboxed iframes,
// storage-partitioned third-party contexts); there we fall back to a
// per-page-load in-memory id so the widget still works, just without
// cross-reload continuity.

const memory = new Map<string, string>();

function storageKey(widgetId: string): string {
  return `tamtree-widget:${widgetId}:visitor`;
}

function safeStorage(): Storage | null {
  try {
    const store = window.localStorage;
    const probe = '__tamtree_probe__';
    store.setItem(probe, '1');
    store.removeItem(probe);
    return store;
  } catch {
    return null;
  }
}

/** The visitor id for this widget, or `null` if none is stored yet. */
export function loadVisitorId(widgetId: string): string | null {
  const store = safeStorage();
  if (store) {
    try {
      return store.getItem(storageKey(widgetId));
    } catch {
      /* fall through to memory */
    }
  }
  return memory.get(widgetId) ?? null;
}

/** Persist the visitor id the server resolved (called after `POST .../session`). */
export function saveVisitorId(widgetId: string, visitorId: string): void {
  memory.set(widgetId, visitorId);
  const store = safeStorage();
  if (!store) return;
  try {
    store.setItem(storageKey(widgetId), visitorId);
  } catch {
    /* memory copy already holds it for this page load */
  }
}
