// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { initWidget } from './index';
import type { WidgetConfig } from './types';

const CONFIG: WidgetConfig = {
  widget_id: 'w-1',
  name: 'Shop assistant',
  type: 'chat',
  config: { greeting: 'Hi there!', title: 'Support', mode: 'bubble' },
};

/** A stand-in for the browser `EventSource` (jsdom has none): captures the URL
 * and lets a test drive the SSE stream. */
class MockEventSource {
  static instances: MockEventSource[] = [];
  url: string;
  closed = false;
  private listeners: Record<string, ((event: MessageEvent<string>) => void)[]> = {};
  constructor(url: string) {
    this.url = url;
    MockEventSource.instances.push(this);
  }
  addEventListener(name: string, fn: (event: MessageEvent<string>) => void): void {
    (this.listeners[name] ??= []).push(fn);
  }
  close(): void {
    this.closed = true;
  }
  emit(name: string, data: unknown): void {
    const event = { data: JSON.stringify(data) } as MessageEvent<string>;
    for (const fn of this.listeners[name] ?? []) fn(event);
  }
}

/** Route the runtime's four fetches by URL suffix. */
function mockApi(): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      if (url.endsWith('/config')) return json(CONFIG);
      if (url.endsWith('/session')) {
        return json({ token: 'vt_test', visitor_id: 'visitor-1', expires_in: 604800 });
      }
      if (url.endsWith('/conversation')) return json({ conversation_id: 'conv-1' });
      if (url.endsWith('/message')) return json({ run_id: 'run-1', token: null });
      if (url.endsWith('/upload')) {
        return json({
          id: 'att-1',
          name: 'notes.txt',
          content_type: 'text/plain',
          size: 4,
          key: 'widgets/ws/w-1/visitor-1/att-1',
        });
      }
      throw new Error(`unexpected fetch ${url}`);
    }),
  );
}

function json(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

async function mountAndOpen(): Promise<HTMLElement> {
  const target = document.createElement('div');
  document.body.appendChild(target);
  await initWidget({ widgetId: 'w-1', apiBase: 'https://api.example.com', target });
  (target.querySelector('.tt-launcher') as HTMLButtonElement).click();
  await Promise.resolve();
  return target;
}

async function typeAndSend(target: HTMLElement, text: string): Promise<void> {
  const input = target.querySelector('.tt-input') as HTMLTextAreaElement;
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  // Wait for Preact to flush the controlled-input state (the send button
  // enables) before submitting, so the submit handler sees the typed value.
  const send = target.querySelector('.tt-send') as HTMLButtonElement;
  await vi.waitFor(() => expect(send.disabled).toBe(false));
  (target.querySelector('.tt-composer') as HTMLFormElement).dispatchEvent(
    new Event('submit', { bubbles: true, cancelable: true }),
  );
}

async function attachFile(target: HTMLElement, file: File): Promise<void> {
  const input = target.querySelector('.tt-file-input') as HTMLInputElement;
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  input.dispatchEvent(new Event('change', { bubbles: true }));
  await Promise.resolve();
}

beforeEach(() => {
  MockEventSource.instances = [];
  vi.stubGlobal('EventSource', MockEventSource as unknown as typeof EventSource);
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
  document.head.innerHTML = '';
});

describe('Widget chat (P8.2)', () => {
  it('sends a message, opens the SSE stream, and renders the streamed reply', async () => {
    mockApi();
    const target = await mountAndOpen();

    await typeAndSend(target, 'Where is my order?');

    // The optimistic user message shows immediately.
    await vi.waitFor(() =>
      expect(target.querySelector('.tt-msg-user')?.textContent).toBe('Where is my order?'),
    );

    // Session → conversation → message → stream all resolved.
    await vi.waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const source = MockEventSource.instances[0];
    expect(source.url).toContain('/v1/widgets/w-1/stream');
    expect(source.url).toContain('token=vt_test');
    expect(source.url).toContain('run_id=run-1');

    source.emit('token', { event: 'token', delta: 'It ships ' });
    source.emit('token', { event: 'token', delta: '**today**.' });
    await vi.waitFor(() => {
      const assistant = target.querySelector('.tt-msg-assistant');
      expect(assistant?.innerHTML).toContain('<strong>today</strong>');
    });

    // Terminal event closes the stream (no reconnect loop on a finished run).
    source.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await vi.waitFor(() => expect(source.closed).toBe(true));
  });

  it('shows an error and does not open a stream when the API is unreachable', async () => {
    mockApi();
    (fetch as unknown as ReturnType<typeof vi.fn>).mockImplementation(async (url: string) => {
      if (url.endsWith('/config')) return json(CONFIG);
      throw new Error('network down');
    });
    const target = await mountAndOpen();

    await typeAndSend(target, 'hello');

    await vi.waitFor(() => expect(target.querySelector('.tt-error')).not.toBeNull());
    expect(MockEventSource.instances).toHaveLength(0);
  });
});

describe('Widget file upload (P8.7)', () => {
  it('attaches a file, shows a chip, and sends the ref with the next message', async () => {
    mockApi();
    const target = await mountAndOpen();

    await attachFile(target, new File(['note'], 'notes.txt', { type: 'text/plain' }));
    await vi.waitFor(() =>
      expect(target.querySelector('.tt-attachments .tt-file-chip')?.textContent).toContain(
        'notes.txt',
      ),
    );

    await typeAndSend(target, 'here you go');

    // The message body carries the uploaded ref.
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    const messageCall = fetchMock.mock.calls.find((c) => String(c[0]).endsWith('/message'));
    expect(messageCall).toBeDefined();
    const body = JSON.parse((messageCall![1] as RequestInit).body as string);
    expect(body.attachments[0].key).toBe('widgets/ws/w-1/visitor-1/att-1');

    // The sent user turn shows the file chip, and the composer chip clears.
    await vi.waitFor(() =>
      expect(target.querySelector('.tt-msg-user .tt-file-chip')?.textContent).toContain(
        'notes.txt',
      ),
    );
    expect(target.querySelector('.tt-attachments')).toBeNull();
  });

  it('surfaces the server reject reason when an upload fails', async () => {
    mockApi();
    (fetch as unknown as ReturnType<typeof vi.fn>).mockImplementation(async (url: string) => {
      if (url.endsWith('/config')) return json(CONFIG);
      if (url.endsWith('/session')) {
        return json({ token: 'vt_test', visitor_id: 'visitor-1', expires_in: 604800 });
      }
      if (url.endsWith('/conversation')) return json({ conversation_id: 'conv-1' });
      if (url.endsWith('/upload')) {
        return new Response(
          JSON.stringify({ error: { code: 'payload_too_large', message: 'the file is too large' } }),
          { status: 413 },
        );
      }
      throw new Error(`unexpected fetch ${url}`);
    });
    const target = await mountAndOpen();

    await attachFile(target, new File(['x'], 'big.png', { type: 'image/png' }));
    await vi.waitFor(() =>
      expect(target.querySelector('.tt-file-error')?.textContent).toBe('the file is too large'),
    );
    expect(target.querySelector('.tt-file-chip')).toBeNull();
  });
});

describe('Widget expand + new chat (shipped by default)', () => {
  it('toggles the panel into a fullscreen overlay and back', async () => {
    mockApi();
    const target = await mountAndOpen();

    const panel = target.querySelector('.tt-panel') as HTMLElement;
    expect(panel.classList.contains('tt-expanded')).toBe(false);

    const expandButton = target.querySelector('.tt-expand') as HTMLButtonElement;
    expect(expandButton.getAttribute('aria-label')).toBe('Expand');

    expandButton.click();
    await Promise.resolve();
    expect(target.querySelector('.tt-panel')?.classList.contains('tt-expanded')).toBe(true);
    expect(target.querySelector('.tt-expand')?.getAttribute('aria-label')).toBe('Collapse');

    (target.querySelector('.tt-expand') as HTMLButtonElement).click();
    await Promise.resolve();
    expect(target.querySelector('.tt-panel')?.classList.contains('tt-expanded')).toBe(false);
  });

  it('clears the transcript and opens a genuinely new thread on the next message', async () => {
    mockApi();
    const target = await mountAndOpen();

    await typeAndSend(target, 'first question');
    await vi.waitFor(() => expect(target.querySelector('.tt-msg-user')).not.toBeNull());
    await vi.waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    MockEventSource.instances[0].emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    (target.querySelector('.tt-newchat') as HTMLButtonElement).click();
    await Promise.resolve();
    expect(target.querySelector('.tt-msg-user')).toBeNull();
    expect(target.querySelector('.tt-greeting')).not.toBeNull();

    await typeAndSend(target, 'second question, new thread');
    // Wait for the whole session→conversation→message→stream chain to
    // resolve (the optimistic user bubble alone renders before those await).
    await vi.waitFor(() => expect(MockEventSource.instances).toHaveLength(2));

    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    const conversationCalls = fetchMock.mock.calls.filter((c) => String(c[0]).endsWith('/conversation'));
    expect(conversationCalls).toHaveLength(2);
    expect(JSON.parse((conversationCalls[0][1] as RequestInit).body as string)).toEqual({ new: false });
    expect(JSON.parse((conversationCalls[1][1] as RequestInit).body as string)).toEqual({ new: true });
  });
});

describe('Widget shell polish (Phase 1)', () => {
  it('holds the panel mounted in a closing state, then unmounts it', async () => {
    vi.useFakeTimers();
    try {
      mockApi();
      const target = await mountAndOpen();
      expect(target.querySelector('.tt-panel')).not.toBeNull();

      (target.querySelector('.tt-close') as HTMLButtonElement).click();
      await Promise.resolve();
      // Still mounted — this is the window the exit animation plays in.
      const panel = target.querySelector('.tt-panel');
      expect(panel).not.toBeNull();
      expect(panel?.classList.contains('tt-closing')).toBe(true);

      vi.advanceTimersByTime(200);
      await Promise.resolve();
      expect(target.querySelector('.tt-panel')).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('reopens immediately when the launcher is clicked mid-close', async () => {
    vi.useFakeTimers();
    try {
      mockApi();
      const target = await mountAndOpen();
      (target.querySelector('.tt-close') as HTMLButtonElement).click();
      await Promise.resolve();
      expect(target.querySelector('.tt-panel')?.classList.contains('tt-closing')).toBe(true);

      (target.querySelector('.tt-launcher') as HTMLButtonElement).click();
      await Promise.resolve();
      expect(target.querySelector('.tt-panel')?.classList.contains('tt-closing')).toBe(false);

      // The cancelled close must not fire later and yank the panel away.
      vi.advanceTimersByTime(500);
      await Promise.resolve();
      expect(target.querySelector('.tt-panel')).not.toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('badges the launcher when a turn completes while closed, and clears it on open', async () => {
    mockApi();
    const target = await mountAndOpen();

    await typeAndSend(target, 'are you there?');
    await vi.waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const stream = MockEventSource.instances[0];

    // Completing while the panel is open must not badge anything.
    stream.emit('token', { event: 'token', delta: 'yes' });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await vi.waitFor(() => expect(target.querySelector('.tt-msg-assistant')).not.toBeNull());
    expect(target.querySelector('.tt-unread')).toBeNull();

    // Close, then let a second turn finish behind the visitor's back.
    (target.querySelector('.tt-close') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(target.querySelector('.tt-panel')).toBeNull());

    stream.emit('token', { event: 'token', delta: ' — still here' });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await vi.waitFor(() => expect(target.querySelector('.tt-unread')).not.toBeNull());
    expect(target.querySelector('.tt-unread')?.textContent).toBe('1');

    (target.querySelector('.tt-launcher') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(target.querySelector('.tt-panel')).not.toBeNull());
    expect(target.querySelector('.tt-unread')).toBeNull();
  });
});

describe('Widget inline mode', () => {
  it('renders the chat inline with no launcher', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => json({ ...CONFIG, config: { ...CONFIG.config, mode: 'inline' } })),
    );
    const target = document.createElement('div');
    document.body.appendChild(target);
    await initWidget({ widgetId: 'w-1', apiBase: 'https://api.example.com', target });

    expect(target.querySelector('.tt-launcher')).toBeNull();
    expect(target.querySelector('.tt-panel.tt-inline')).not.toBeNull();
    expect(target.querySelector('.tt-composer')).not.toBeNull();
  });
});
