import { render } from 'preact';
import { fetchConfig } from './api';
import { WIDGET_STYLES } from './styles';
import type { WidgetConfig, WidgetOptions } from './types';
import { Widget } from './Widget';

/** A running widget instance — its host container and an `unmount()`. */
export interface WidgetInstance {
  container: HTMLElement;
  config: WidgetConfig;
  unmount(): void;
}

let stylesInjected = false;

function injectStyles(doc: Document): void {
  if (stylesInjected) return;
  const style = doc.createElement('style');
  style.setAttribute('data-tamtree-widget', '');
  style.textContent = WIDGET_STYLES;
  doc.head.appendChild(style);
  stylesInjected = true;
}

/** Read the embed config off the widget's own `<script>` tag:
 * `data-widget-id` (required) and `data-api-base` (defaults to the script's
 * own origin, since the widget is served from the Tamtree API). */
export function readScriptOptions(script: HTMLScriptElement | null): WidgetOptions | null {
  if (!script) return null;
  const widgetId = script.dataset.widgetId;
  if (!widgetId) return null;
  const apiBase = (script.dataset.apiBase || new URL(script.src, location.href).origin).replace(
    /\/$/,
    '',
  );
  return { widgetId, apiBase };
}

/** Fetch the widget's config and mount its Preact UI. Resolves to the running
 * instance, or `null` if the widget is missing/unreachable (logged, never
 * throws into the host page). */
export async function initWidget(options: WidgetOptions): Promise<WidgetInstance | null> {
  let config: WidgetConfig;
  try {
    config = await fetchConfig(options.apiBase, options.widgetId);
  } catch (error) {
    console.warn('[tamtree-widget] failed to load widget config:', error);
    return null;
  }

  const doc = document;
  injectStyles(doc);
  const container = options.target ?? doc.createElement('div');
  container.className = 'tamtree-widget';
  const mode = config.config.mode ?? 'bubble';
  container.classList.add(`tt-mode-${mode}`);
  // `inline` mode renders in the page flow, so it ignores corner docking.
  if (mode !== 'inline') {
    container.classList.add(config.config.position === 'bottom-left' ? 'tt-left' : 'tt-right');
  }
  if (config.config.accent) {
    container.style.setProperty('--tt-accent', config.config.accent);
  }
  container.dataset.widgetId = config.widget_id;
  if (!options.target) doc.body.appendChild(container);

  render(<Widget config={config} apiBase={options.apiBase} />, container);

  return {
    container,
    config,
    unmount() {
      render(null, container);
      if (!options.target) container.remove();
    },
  };
}

/** Auto-boot from the currently-executing `<script>` (captured by the caller
 * before any `await`, since `document.currentScript` is null in async code). */
export async function autoInit(script: HTMLScriptElement | null): Promise<WidgetInstance | null> {
  const options = readScriptOptions(script);
  if (!options) return null;
  return initWidget(options);
}
