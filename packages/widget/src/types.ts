// The public shape of `GET /v1/widgets/{id}/config` (secret-free display
// config the embed renders from). `config` is an open bag so the builder can
// add display keys without a client release; the keys the runtime reads are
// declared below.

/** How the widget presents itself on the host page (P8.2):
 *  - `bubble` — a floating launcher that opens a docked panel (default);
 *  - `window` — the panel opens larger, still docked to a corner;
 *  - `fullscreen` — the panel fills the viewport when open;
 *  - `inline` — no launcher; the chat renders directly into the mount target
 *    (in the page flow), for a host that gives the widget its own region. */
export type WidgetMode = 'bubble' | 'window' | 'fullscreen' | 'inline';

/** T3.4: named so `chat.ts`'s reducer and `Widget.tsx` share one type instead
 *  of each re-deriving the literal union from `WidgetDisplayConfig.transparency`. */
export type WidgetTransparency = 'minimal' | 'grounded';

export interface WidgetDisplayConfig {
  /** Launcher/panel placement. Defaults to `bubble`. */
  mode?: WidgetMode;
  /** Opening line shown when the panel first opens. */
  greeting?: string;
  /** Panel header text; falls back to the widget name. */
  title?: string;
  /** Brand accent color (any CSS color); drives the launcher + header. */
  accent?: string;
  /** Corner the launcher/panel docks to (not used by `inline`). */
  position?: 'bottom-right' | 'bottom-left';
  /** Placeholder shown in the composer input. */
  placeholder?: string;
  /** How much of the crew's working is shown to the visitor:
   *  - `minimal` (default) — replies only; a typing indicator covers the gaps;
   *  - `grounded` — the crew's current step is named while it works
   *    ("Searching Merck Manual…") and a corrected answer says so.
   *
   *  This tier governs *transparency* only. It never governs authority: the
   *  human-in-the-loop affordances (choice buttons on an `input` interrupt,
   *  the "checking with our team" banner and its cancel on an `approval` one)
   *  ship at both tiers, and tool-approval authority reaches the visitor at
   *  neither — that stays with an operator in the Inbox (§6.8, SEC-F3). */
  transparency?: WidgetTransparency;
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

/** The `POST /v1/widgets/{id}/session` result: a `vt_` visitor token plus the
 * resolved visitor id (server-minted on a first visit, persisted client-side). */
export interface WidgetSession {
  token: string;
  visitorId: string;
  expiresIn: number;
}

/** The `POST /v1/widgets/{id}/message` result: the run to stream, and a rolled
 * token when the presented one passed 50 % of its TTL (SEC-E4). */
export interface WidgetMessageResult {
  runId: string;
  token: string | null;
  /** Chat midturn message B6; absent from an older server. */
  messageId?: string;
  /** `started`, `resumed` or `queued` — an open set: anything unknown is
   *  treated as `queued`. */
  disposition?: string;
}

/** A stored upload (P8.7): the `POST /v1/widgets/{id}/upload` result. The
 * bytes live server-side under `key`; the widget lists the ref on its next
 * message and the crew renders it (image / inline text / named reference). */
export interface AttachmentRef {
  id: string;
  name: string;
  content_type: string;
  size: number;
  key: string;
}
