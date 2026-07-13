import { useState } from 'preact/hooks';
import type { WidgetConfig } from './types';

interface WidgetProps {
  config: WidgetConfig;
}

/** The P8.1 runtime shell: a launcher that opens a themed panel with a header
 * and a body region (`.tt-body`). The chat transcript, streaming, composer, and
 * the additional display modes land in P8.2 — this component owns the mount,
 * open/close state, and theming so P8.2 only fills the body. */
export function Widget({ config }: WidgetProps) {
  const [open, setOpen] = useState(false);
  const title = config.config.title || config.name;
  const greeting = config.config.greeting || 'How can we help?';

  return (
    <>
      {open && (
        <div class="tt-panel" role="dialog" aria-label={title}>
          <div class="tt-header">
            <span class="tt-title">{title}</span>
            <button class="tt-close" aria-label="Close" onClick={() => setOpen(false)}>
              ×
            </button>
          </div>
          <div class="tt-body">
            <p class="tt-greeting">{greeting}</p>
          </div>
        </div>
      )}
      <button
        class="tt-launcher"
        aria-label={open ? 'Close chat' : `Open ${title}`}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <ChatIcon />
      </button>
    </>
  );
}

function ChatIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path
        d="M21 11.5a8.38 8.38 0 0 1-8.5 8.5 8.5 8.5 0 0 1-3.8-.9L3 21l1.9-5.7A8.38 8.38 0 0 1 4 11.5 8.5 8.5 0 0 1 12.5 3 8.38 8.38 0 0 1 21 11.5z"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  );
}
