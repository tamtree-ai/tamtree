# Embeddable widget

The Tamtree widget lets you drop a chat surface backed by a published crew flow
into any website — a support assistant on your marketing site, an internal
helper in a wiki page.

!!! note "Availability"
    The embeddable widget ships in v0.1. It builds on the public `/v1` run
    stream, which is cross-origin and header-authenticated by design, so no new
    service is needed — the widget talks to the same `/v1` API as everything
    else.

## The embed

A published flow's widget is embedded with a small script snippet and a mount
element:

```html
<div id="tamtree-widget"></div>
<script
  src="https://your-tamtree-host/widget/embed.js"
  data-flow="<flow-id>"
  data-token="<public-widget-token>"
  async
></script>
```

- `data-flow` — the published crew flow to converse with.
- `data-token` — a **public, scoped** widget token (not a full API key): it may
  only start conversations and stream their responses for the one flow.

## Cross-origin & CORS

The widget is served from your site's origin and calls the Tamtree `/v1` API
cross-origin. Set `TAMTREE_PUBLIC_URL` and the allowed widget origins so CORS
permits the embedding page. Because `/v1` is header-authenticated (not
cookie-based), no third-party-cookie handling is involved.

## Safety

The widget is subject to the same guardrails and human-in-the-loop rules as any
crew run: risky actions route through the inbox, and per-flow guardrails apply to
every message.
