# Embeddable widget

The Tamtree widget lets you drop a chat surface backed by a crew flow into any
website — a support assistant on your marketing site, an internal helper in a
wiki page.

!!! note "Availability"
    The embeddable widget ships in v0.1. It builds on the public `/v1` run
    stream, which is cross-origin and header-authenticated by design, so no new
    service is needed — the widget talks to the same Tamtree API as everything
    else.

## Build a widget

In the studio, open **Widgets** (under *Connect*) and create one:

1. **Name** it and pick the **crew workflow** it drives (chat widgets run on a
   crew).
2. Tune the **display** — mode (bubble / window / fullscreen / inline), accent
   color, header title, greeting, and composer placeholder.
3. Add the **origins** allowed to embed it (one per line, e.g.
   `https://example.com`), or `*` to allow any.
4. Save, then copy an **embed snippet**.

The display config lives server-side, keyed by the widget id — editing it in the
builder updates every embed without re-pasting the snippet.

## The embed

The builder gives you three variants of the same embed. The default is a single
script tag:

```html
<script
  src="https://your-tamtree-host/widget.js"
  data-widget-id="<widget-id>"
  data-api-base="https://your-tamtree-host"
  defer
></script>
```

- `data-widget-id` — the widget to load (its display config + crew).
- `data-api-base` — the Tamtree host the widget talks to; defaults to the
  script's own origin, so it can be omitted when the bundle is served from that
  host.

The **React** variant mounts the same loader from a component; the **iframe**
variant embeds a first-party hosted page (`/widget/<widget-id>/embed`) for hosts
that can't run arbitrary scripts.

The widget bundle is served by the API at `GET /widget.js` (built from
`@tamtree/widget`); the production image builds and serves it automatically.

## Cross-origin & security

- **Origin allowlist (SEC-E4).** A visitor session is only minted for a request
  whose `Origin` is on the widget's allowlist; the message and stream endpoints
  re-check the origin against the session token on every connect. The iframe
  variant is served from your Tamtree host, so add that host's origin (or `*`)
  to the allowlist for it.
- **Visitor tokens.** `POST /v1/widgets/{id}/session` mints a short-lived,
  HMAC-signed `vt_` token bound to `{widget, visitor, workspace, origin}` — not a
  full API key. Because auth is header/token-based (not cookies), no
  third-party-cookie handling is involved.
- **No secrets in any payload.** The public config, bundle, and stream carry no
  workspace secrets; markdown is rendered through an allowlist sanitizer.

## Safety

The widget is an untrusted channel (§6.8): it is subject to the same guardrails
and human-in-the-loop rules as any crew run — risky actions route through the
inbox, and per-flow guardrails apply to every message. Set a per-visitor rate
limit on the widget to bound abuse.
