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
   color, header title, greeting, composer placeholder, and the
   [transparency tier](#transparency) (minimal / grounded).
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

!!! tip "The iframe variant is the security-recommended embed"
    The script and React variants run the widget's code **inside your page's
    origin**: whatever `widget.js` does, it does with your page's cookies, DOM
    and storage. If the Tamtree host or its build pipeline were ever
    compromised, every site embedding the script would be too. The iframe
    variant runs in the Tamtree host's own origin, so the browser keeps it
    apart from your page. Prefer it wherever its fixed frame fits your layout.
    The script embed also trusts `data-api-base` as written in your page;
    that is inherent to script embeds.

The widget bundle is served by the API at `GET /widget.js` (built from
`@tamtree/widget`); the production image builds and serves it automatically.

## Cross-origin & security

- **Origin allowlist (SEC-E4).** A visitor session is only minted for a request
  whose `Origin` is on the widget's allowlist; the message and stream endpoints
  re-check the origin against the session token on every connect. The iframe
  variant is served from your Tamtree host, so add that host's origin to the
  allowlist for it. `*` (any site) is accepted on a self-hosted deployment
  but refused on hosted Tamtree.
- **Visitor tokens.** `POST /v1/widgets/{id}/session` mints a short-lived,
  HMAC-signed `vt_` token bound to `{widget, visitor, workspace, origin}` — not a
  full API key. Because auth is header/token-based (not cookies), no
  third-party-cookie handling is involved.
- **Stream tickets.** `EventSource` cannot send an `Authorization` header, so
  the widget never puts its `vt_` token in the stream URL. It first exchanges
  the token, as a header, at `POST /v1/widgets/{id}/stream-ticket` for a
  one-use ticket that is valid for 60 seconds and bound to one run. A ticket
  that ends up in a proxy or CDN log is worthless by the time anyone reads it.
  When the connection drops, the widget fetches a fresh ticket and resumes
  where it left off.
- **Rate limits.** Each visitor has a per-minute message budget (the widget's
  `rate_limit_rpm`). Minting sessions is limited per client IP, so a new
  visitor id does not reset that budget, and every widget also has a ceiling
  across all its visitors (`TAMTREE_WIDGET_MAX_RPM`).
- **No secrets in any payload.** The public config, bundle, and stream carry no
  workspace secrets; markdown is rendered through an allowlist sanitizer.

## File upload

Visitors can attach files to a chat message. The composer's attach control
uploads each file to `POST /v1/widgets/{id}/upload` (visitor-token + origin
re-check, per-visitor rate limit) and lists the returned reference on the next
message; the crew then sees images as image blocks and text/CSV/Markdown inline,
with a named reference for PDFs and anything else.

Uploads are handled as an untrusted channel:

- **Allowlist.** Only `image/png|jpeg|gif|webp`, `text/plain|markdown|csv`, and
  `application/pdf` are accepted (anything else → `415`).
- **Size cap.** A hard per-file limit (`TAMTREE_WIDGET_MAX_UPLOAD_BYTES`, default
  5 MiB) is enforced before storage (`413`).
- **Secret scan.** Text uploads are scanned for credential-like content and
  rejected on a hit (`422`) — a visitor cannot smuggle a secret into the crew's
  context via an attachment.
- **Ownership.** A stored upload is namespaced by workspace + widget + visitor, so
  one visitor can never reference another visitor's (or another widget's) file.

## Transparency

The **Transparency** field on the display config (`minimal` by default, or
`grounded`) governs how much of the crew's working is shown to the visitor
while a turn is in flight — nothing else.

- **`minimal`** — replies only. A typing indicator covers the gaps while the
  crew thinks, calls tools, and reads results.
- **`grounded`** — the typing indicator is replaced by a one-line status
  ("Using knowledge_search…") that follows the crew's current step, and a
  reply that a guardrail retracted and regenerated gets a short, non-alarming
  note ("This answer was reviewed and corrected") instead of silently
  swapping out from under the visitor. Neither is a trace log: there is no
  scrollback and no history kept, just what is happening right now.

Reach for `grounded` on a flow where visitors benefit from knowing the crew is
doing real work (a knowledge-base lookup, a multi-step task) rather than just
waiting; `minimal` suits a flow that answers quickly enough that narrating the
steps would only add noise.

**This tier never governs authority.** The human-in-the-loop affordances below
— choice buttons on an `input` interrupt, the "checking with our team" banner
and its cancel on an `approval` one — ship identically at both tiers, and
tool-approval authority reaches the visitor at neither. Turning on `grounded`
makes the crew's working more visible; it does not open any new door.

## Human-in-the-loop

A crew run can pause for a person in two different ways, and the widget treats
them differently because **they are not addressed to the same person**. Getting
this distinction right is the difference between a good confirmation step and a
security hole, so it is worth reading before you design a flow that pauses.

### `input` — the crew asking the visitor

`request_human_input()` asks the person in the chat. The question appears as an
ordinary assistant message and the composer stays open for a free-text reply.

Pass `choices` to offer tappable options instead of making them type:

```python
request_human_input(
    "Before I look that up — is this for general reference, or are you "
    "describing your own situation?",
    choices=["General reference", "My own situation"],
)
```

Each option renders as a button; tapping one sends that text as the visitor's
reply. **The reply is still free text** — `choices` is a UI affordance, not a
constraint, and a visitor can always type something that is not on the list. Your
flow must handle an off-list answer. Omit `choices` entirely and you get today's
free-text behavior, unchanged.

### `approval` — an operator reviewing a tool call

When a flow gates a side-effecting tool, the run parks for an **operator**, in
the inbox. The visitor sees only that a review is happening ("Checking with our
team before going ahead…") and never what is being reviewed — the tool name and
its arguments stay operator-side.

The widget offers the visitor **no way to approve, reject, or edit** such a call,
at any configuration, and this is not a gap waiting to be filled. The approval
gate exists to put a *second, trusted* party between an untrusted request and a
side effect. On a widget run the visitor is that untrusted party by definition:
their message is what triggered the tool call. Letting them wave it through would
not merely look worse, it would remove the control entirely (SEC-F3).

!!! warning "Do not rebuild approval out of `input`"
    It is tempting to skip the inbox by asking the visitor for approval directly
    — `request_human_input("Shall I issue the refund?", choices=["Yes", "No"])`
    — and then calling the tool on a "Yes". This hands the untrusted party the
    exact authority the gate was there to withhold, while *looking* like a
    review happened. If a tool needs approval, gate the tool; use `input` for
    things that are genuinely the visitor's own to decide, such as what they
    meant or what they want.

### Cancel — the visitor's own stop

While a run is working or parked, the visitor can withdraw **their own** request.
The approval banner offers this as *Cancel this request*, and it works for either
pause kind — someone may want out of a slow turn generally, not only a pending
review. It is served by `POST /v1/widgets/{id}/cancel`, which re-checks origin
and visitor token and confirms the run belongs to that visitor's own thread; a
run they do not own is indistinguishable from one that does not exist.

This is a genuinely different authority from approving a tool call. Stopping
something you asked for is yours; letting a side effect through is not.

## Look and feel

Beyond the accent color and header text, the widget's presentation needs no
configuration. Panel open/close, message entrance, launcher pulse, the unread
badge, smooth scrolling and hover/press feedback are always on, and all of it
respects `prefers-reduced-motion` — a visitor who has asked their system for
less motion gets a plain, instant shell instead. There is nothing to enable and
no motion setting to get wrong.

## Safety

The widget is an untrusted channel (§6.8): it is subject to the same guardrails
and human-in-the-loop rules as any crew run — risky actions route through the
inbox (see above), and per-flow guardrails apply to every message. Set a
per-visitor rate limit on the widget to bound abuse.
