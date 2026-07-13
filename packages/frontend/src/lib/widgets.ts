/**
 * P8.5 widget builder (WS6): `/api/widgets` mirrors (`widgets_api.py`). A widget
 * is a workspace's embeddable entry point onto a crew flow — a name, the flow it
 * drives, the origins allowed to embed it (SEC-E4 allowlist), and a secret-free
 * display `config` the runtime renders from. The embed snippet references the
 * server-served bundle by `widget_id`, so config edits go live without re-pasting.
 */

import { api } from './api';

/** Display keys the widget runtime reads (mirrors `@tamtree/widget` types). */
export interface WidgetDisplayConfig {
  mode?: 'bubble' | 'window' | 'fullscreen' | 'inline';
  greeting?: string;
  title?: string;
  accent?: string;
  position?: 'bottom-right' | 'bottom-left';
  placeholder?: string;
}

export interface Widget {
  id: string;
  name: string;
  flow_id: string;
  widget_type: string;
  allowed_origins: string[];
  config: WidgetDisplayConfig;
  rate_limit_rpm: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface WidgetCreate {
  name: string;
  flow_id: string;
  widget_type?: string;
  allowed_origins?: string[];
  config?: WidgetDisplayConfig;
  rate_limit_rpm?: number | null;
  is_active?: boolean;
}

export type WidgetUpdate = Partial<
  Pick<Widget, 'name' | 'allowed_origins' | 'config' | 'rate_limit_rpm' | 'is_active'>
>;

export const listWidgets = () => api<Widget[]>('/api/widgets');

export const createWidget = (body: WidgetCreate) =>
  api<Widget>('/api/widgets', { method: 'POST', body });

export const updateWidget = (id: string, body: WidgetUpdate) =>
  api<Widget>(`/api/widgets/${id}`, { method: 'PATCH', body });

export const deleteWidget = (id: string) =>
  api<void>(`/api/widgets/${id}`, { method: 'DELETE' });

/** The Tamtree host that serves the widget bundle + API. In the co-served prod
 * topology (P10.1) the studio, API, and `/widget.js` share this origin. */
export function widgetHostOrigin(): string {
  return typeof window === 'undefined' ? '' : window.location.origin;
}

export type EmbedVariant = 'script' | 'react' | 'iframe';

/**
 * The copy-paste embed snippet for a widget. `script` is the drop-in `<script>`
 * (bubble/window/fullscreen/inline per the widget's config); `react` mounts the
 * same loader from a component; `iframe` embeds the first-party hosted page for
 * hosts that can't run arbitrary scripts.
 */
export function embedSnippet(variant: EmbedVariant, widgetId: string, origin: string): string {
  const host = origin.replace(/\/$/, '');
  if (variant === 'react') {
    return `import { useEffect } from 'react';

export function TamtreeWidget() {
  useEffect(() => {
    const s = document.createElement('script');
    s.src = '${host}/widget.js';
    s.dataset.widgetId = '${widgetId}';
    s.dataset.apiBase = '${host}';
    s.defer = true;
    document.body.appendChild(s);
    return () => s.remove();
  }, []);
  return null;
}`;
  }
  if (variant === 'iframe') {
    return `<iframe
  src="${host}/widget/${widgetId}/embed"
  title="Chat"
  style="border:0;width:400px;height:600px;max-width:100%"
></iframe>`;
  }
  return `<script
  src="${host}/widget.js"
  data-widget-id="${widgetId}"
  data-api-base="${host}"
  defer
></script>`;
}
