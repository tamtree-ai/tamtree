// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { WIDGET_VERSION, initWidget } from './index';
import { readScriptOptions } from './bootstrap';
import type { WidgetConfig } from './types';

const CONFIG: WidgetConfig = {
  widget_id: 'w-1',
  name: 'Shop assistant',
  type: 'chat',
  config: { greeting: 'Hi there!', accent: '#123456', title: 'Support' },
};

function mockConfig(config: WidgetConfig = CONFIG): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(config), { status: 200 })),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
  document.head.innerHTML = '';
});

describe('readScriptOptions', () => {
  it('reads data-widget-id and defaults the API base to the script origin', () => {
    const script = document.createElement('script');
    script.src = 'https://api.example.com/widget/tamtree-widget.js';
    script.dataset.widgetId = 'abc';
    expect(readScriptOptions(script)).toEqual({
      widgetId: 'abc',
      apiBase: 'https://api.example.com',
    });
  });

  it('honors an explicit data-api-base (trailing slash trimmed)', () => {
    const script = document.createElement('script');
    script.src = 'https://cdn.example.com/tamtree-widget.js';
    script.dataset.widgetId = 'abc';
    script.dataset.apiBase = 'https://api.example.com/';
    expect(readScriptOptions(script)?.apiBase).toBe('https://api.example.com');
  });

  it('returns null without a widget id', () => {
    const script = document.createElement('script');
    script.src = 'https://api.example.com/tamtree-widget.js';
    expect(readScriptOptions(script)).toBeNull();
    expect(readScriptOptions(null)).toBeNull();
  });
});

describe('initWidget', () => {
  it('exposes a version', () => {
    expect(WIDGET_VERSION).toBe('0.1.0-dev.0');
  });

  it('fetches config, injects scoped styles, and mounts a launcher', async () => {
    mockConfig();
    const target = document.createElement('div');
    document.body.appendChild(target);

    const instance = await initWidget({
      widgetId: 'w-1',
      apiBase: 'https://api.example.com',
      target,
    });

    expect(fetch).toHaveBeenCalledWith(
      'https://api.example.com/v1/widgets/w-1/config',
      expect.anything(),
    );
    expect(instance).not.toBeNull();
    expect(document.querySelector('style[data-tamtree-widget]')).not.toBeNull();
    expect(target.querySelector('.tt-launcher')).not.toBeNull();
    // Panel is closed until the launcher is clicked.
    expect(target.querySelector('.tt-panel')).toBeNull();
    expect(target.style.getPropertyValue('--tt-accent')).toBe('#123456');
  });

  it('opens the panel with the greeting on launcher click', async () => {
    mockConfig();
    const target = document.createElement('div');
    await initWidget({ widgetId: 'w-1', apiBase: 'https://api.example.com', target });

    (target.querySelector('.tt-launcher') as HTMLButtonElement).click();
    await Promise.resolve();

    const panel = target.querySelector('.tt-panel');
    expect(panel).not.toBeNull();
    expect(panel?.querySelector('.tt-title')?.textContent).toBe('Support');
    expect(panel?.querySelector('.tt-greeting')?.textContent).toBe('Hi there!');
  });

  it('returns null and does not throw when the widget is unreachable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('nope', { status: 404 })),
    );
    const target = document.createElement('div');
    const instance = await initWidget({
      widgetId: 'missing',
      apiBase: 'https://api.example.com',
      target,
    });
    expect(instance).toBeNull();
    expect(target.querySelector('.tt-launcher')).toBeNull();
  });
});
