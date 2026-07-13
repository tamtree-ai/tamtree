// The public shape of `GET /v1/widgets/{id}/config` (secret-free display
// config the embed renders from). `config` is an open bag so the builder can
// add display keys without a client release; P8.1 reads the ones below.

export interface WidgetDisplayConfig {
  /** Launcher/panel placement. P8.2 adds window/fullscreen/inline. */
  mode?: 'bubble';
  /** Opening line shown when the panel first opens. */
  greeting?: string;
  /** Panel header text; falls back to the widget name. */
  title?: string;
  /** Brand accent color (any CSS color); drives the launcher + header. */
  accent?: string;
  /** Corner the launcher docks to. */
  position?: 'bottom-right' | 'bottom-left';
  [key: string]: unknown;
}

export interface WidgetConfig {
  widget_id: string;
  name: string;
  type: string;
  config: WidgetDisplayConfig;
}

export interface WidgetOptions {
  /** The `widgets` row id (from the embed's `data-widget-id`). */
  widgetId: string;
  /** Tamtree API origin, e.g. `https://app.example.com` (no trailing slash). */
  apiBase: string;
  /** Where to mount; defaults to a container appended to `document.body`. */
  target?: HTMLElement;
}
