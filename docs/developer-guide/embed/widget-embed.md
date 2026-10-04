# Embedding the widget

Add a Tamtree chat widget to a site with a script tag, a React component or an iframe, and understand how it stays secure across origins.

!!! info "Before you start"
    For developers adding the widget to a website or app. Someone needs to have created the widget in the app; [Chat widget](../../user-guide/workspace/widget.md) shows how. Takes about 15 minutes.

## What it is

The widget is a chat window backed by a crew workflow. It uses the public `/v1` run stream, which works across origins and authenticates with headers, so it needs no extra service: it talks to the same Tamtree API as everything else. The API serves the widget's code at `GET /widget.js`, built from `@tamtree/widget`; the production image builds and serves it automatically.

The widget's look is stored in Tamtree, keyed by the widget id, so editing it in the app updates every embed without changing the snippet.

```mermaid
sequenceDiagram
    participant P as Your page
    participant W as Widget
    participant T as Tamtree /v1
    W->>T: POST /widgets/{id}/session (Origin checked)
    T-->>W: vt_ visitor token
    W->>T: message (token in header)
    W->>T: POST /widgets/{id}/stream-ticket
    T-->>W: one-use ticket, 60 s
    W->>T: EventSource stream with ticket
    T-->>W: reply, as it is written
```

## The three embeds

The app's *Embed snippet* box gives the same embed in three forms. The default is a script tag:

```html
<script
  src="https://your-tamtree-host/widget.js"
  data-widget-id="<widget-id>"
  data-api-base="https://your-tamtree-host"
  defer
></script>
```

- `data-widget-id` is the widget to load, with its look and crew.
- `data-api-base` is the Tamtree host the widget talks to. It defaults to the script's own origin, so you can leave it out when `widget.js` is served from that host.

The *React* form mounts the same loader from a component. The *iframe* form embeds a page Tamtree hosts itself, `/widget/<widget-id>/embed`, for hosts that cannot run outside scripts.

!!! tip "Prefer the iframe"
    The script and React forms run the widget's code inside your page's origin, so `widget.js` acts with your page's cookies, page content and storage. If the Tamtree host or its build were ever compromised, every site embedding the script would be too. The iframe runs in the Tamtree host's own origin, and the browser keeps it apart from your page. Use it wherever its fixed frame fits your layout. The script form also trusts `data-api-base` as written in your page; every script embed works that way.

## Security across origins

- **Allowed origins.** Tamtree only starts a visitor session for a request whose `Origin` is on the widget's list. The message and stream endpoints check the origin against the session token again on every connection. The iframe is served from your Tamtree host, so that host's origin must be on the list for it. `*` (any site) is accepted on a self-hosted install and refused on hosted Tamtree.
- **Visitor tokens.** `POST /v1/widgets/{id}/session` returns a short-lived, HMAC-signed `vt_` token bound to the widget, the visitor, the workspace and the origin. It is not an API key. Authentication uses headers, not cookies, so third-party cookie rules do not affect it.
- **Stream tickets.** `EventSource` cannot send an `Authorization` header, so the widget never puts its token in the stream address. It first trades the token, sent as a header, at `POST /v1/widgets/{id}/stream-ticket` for a one-use ticket valid for 60 seconds and bound to one run. A ticket that ends up in a proxy or CDN log is useless by the time anyone reads it. When a connection drops, the widget gets a new ticket and carries on where it stopped.
- **Rate limits.** Each visitor has a per-minute message limit (the widget's `rate_limit_rpm`). Starting sessions is limited per client IP, so a new visitor id does not reset it, and each widget has a ceiling across all its visitors (`TAMTREE_WIDGET_MAX_RPM`).
- **No secrets.** The public settings, the code and the stream carry no workspace secrets. Markdown in replies is rendered through an allowlist sanitizer.

## File uploads

The attach control uploads each file to `POST /v1/widgets/{id}/upload`, which checks the visitor token and origin again and applies the per-visitor rate limit. The returned reference goes with the next message. The crew sees images as images, text, CSV and Markdown inline, and a named reference for PDFs and anything else.

Uploads are treated as untrusted:

| Rule | Detail |
|---|---|
| Allowed types | `image/png`, `image/jpeg`, `image/gif`, `image/webp`, `text/plain`, `text/markdown`, `text/csv`, `application/pdf`. Anything else gets `415`. |
| Size limit | Per file, `TAMTREE_WIDGET_MAX_UPLOAD_BYTES`, 5 MiB by default, checked before anything is stored. Larger files get `413`. |
| Secret scan | Text uploads that look like they contain credentials are refused with `422`, so a visitor cannot slip a secret into the crew's context. |
| Ownership | Each stored file belongs to one workspace, widget and visitor, so no visitor can reach another visitor's or another widget's file. |

## Pausing for a person

A crew run can pause in two ways, addressed to different people.

### `input`: the crew asks the visitor

`request_human_input()` asks the person in the chat. The question appears as a normal assistant message, and the message box stays open for a free-text reply. Pass `choices` to offer buttons:

```python
request_human_input(
    "Before I look that up — is this for general reference, or are you "
    "describing your own situation?",
    choices=["General reference", "My own situation"],
)
```

Tapping a button sends its text as the reply. The reply is still free text: `choices` only adds buttons, and a visitor can type something else. Your workflow must handle an answer that is not on the list. Leave out `choices` for a plain text reply.

### `approval`: your team reviews a tool call

When a workflow requires approval for a tool that changes things, the run waits for someone in the workspace, who answers on the run's page. The visitor only sees that a review is happening (*Checking with our team before going ahead…*), never which tool or what values.

The widget gives the visitor no way to approve, reject or edit that call, in any setting. Approval puts a second, trusted person between an untrusted request and its effect. On a widget run, the visitor is the untrusted party, because their message triggered the call. Letting them approve it would remove the check.

!!! warning "Do not rebuild approval out of `input`"
    It is tempting to skip the review by asking the visitor, `request_human_input("Shall I issue the refund?", choices=["Yes", "No"])`, and then calling the tool on "Yes". That gives the untrusted party exactly the authority the check was meant to withhold, while looking as if a review happened. If a tool needs approval, require approval for the tool. Use `input` for things the visitor really does decide, such as what they meant or what they want.

### Cancel

While a run is working or waiting, the visitor can withdraw their own request with *Cancel this request*, for either kind of pause. It calls `POST /v1/widgets/{id}/cancel`, which checks the origin and visitor token again and confirms the run belongs to that visitor's own conversation. To anyone else, a run they do not own looks the same as one that does not exist.

Stopping your own request is the visitor's right. Letting a risky action through is not.

## Look and feel

Opening and closing, new messages, the launcher's pulse, the unread badge, smooth scrolling and hover feedback are always on, and all of them respect `prefers-reduced-motion`.

## Next

- [End users and privacy](end-users-and-privacy.md) covers widget visitors as end users, and erasing their data.
- [API](../connect/api.md) covers the rest of `/v1`.
