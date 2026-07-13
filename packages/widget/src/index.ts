import { autoInit, initWidget, readScriptOptions } from './bootstrap';

export const WIDGET_VERSION = '0.1.0-dev.0';

export { initWidget, readScriptOptions, autoInit };
export type { WidgetInstance } from './bootstrap';
export type { WidgetConfig, WidgetDisplayConfig, WidgetOptions } from './types';

// Auto-boot when embedded via `<script src=".../tamtree-widget.js"
// data-widget-id="…" defer>`: capture the executing script synchronously (it is
// null once we `await`), then initialize if it carries a widget id. Importing
// this module programmatically (ESM, tests) is a no-op — there is no such
// script — so consumers call `initWidget()` themselves.
const currentScript =
  typeof document !== 'undefined' ? (document.currentScript as HTMLScriptElement | null) : null;

if (currentScript?.dataset.widgetId) {
  void autoInit(currentScript);
}
