import type {
  AttachmentRef,
  WidgetConfig,
  WidgetMessageResult,
  WidgetSession,
} from './types';

export class WidgetApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    options?: ErrorOptions,
  ) {
    super(message, options);
  }
}

function endpoint(apiBase: string, widgetId: string, suffix: string): string {
  return `${apiBase}/v1/widgets/${encodeURIComponent(widgetId)}/${suffix}`;
}

async function request<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (cause) {
    throw new WidgetApiError('could not reach the Tamtree API', undefined, { cause });
  }
  if (!response.ok) {
    // Surface the §11.1 envelope's plain-language message when present, so a
    // reject (too large / disallowed type / secret found) reads for a visitor.
    let message = `widget request failed (${response.status})`;
    try {
      const body = (await response.json()) as { error?: { message?: unknown } };
      if (typeof body?.error?.message === 'string' && body.error.message) {
        message = body.error.message;
      }
    } catch {
      // non-JSON body — keep the generic message
    }
    throw new WidgetApiError(message, response.status);
  }
  return (await response.json()) as T;
}

/** Fetch a widget's public display config. Throws `WidgetApiError` on a
 * missing/inactive widget (404) or any non-2xx response. */
export async function fetchConfig(apiBase: string, widgetId: string): Promise<WidgetConfig> {
  return request<WidgetConfig>(endpoint(apiBase, widgetId, 'config'), {
    headers: { accept: 'application/json' },
  });
}

/** Mint a visitor session (SEC-E4): the server checks the request `Origin`
 * against the widget's allowlist, then returns a `vt_` token bound to
 * (widget, visitor, workspace, origin). Passing a stored `visitorId` keeps a
 * returning visitor on the same `end_users` identity (and crew memory). */
export async function createSession(
  apiBase: string,
  widgetId: string,
  visitorId: string | null,
): Promise<WidgetSession> {
  const out = await request<{ token: string; visitor_id: string; expires_in: number }>(
    endpoint(apiBase, widgetId, 'session'),
    {
      method: 'POST',
      headers: { 'content-type': 'application/json', accept: 'application/json' },
      body: JSON.stringify({ visitor_id: visitorId }),
    },
  );
  return { token: out.token, visitorId: out.visitor_id, expiresIn: out.expires_in };
}

/** Open (or reuse) the visitor's durable thread on the widget's crew flow. The
 * server returns the most recent thread for this visitor, so a reload continues
 * the same conversation — unless `forceNew` (the "New chat" button) asks for a
 * fresh thread instead. */
export async function openConversation(
  apiBase: string,
  widgetId: string,
  token: string,
  forceNew = false,
): Promise<string> {
  const out = await request<{ conversation_id: string }>(
    endpoint(apiBase, widgetId, 'conversation'),
    {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        'content-type': 'application/json',
        accept: 'application/json',
      },
      body: JSON.stringify({ new: forceNew }),
    },
  );
  return out.conversation_id;
}

/** Send one visitor turn. Returns the run id to stream and, when the presented
 * token has passed half its TTL, a freshly rolled token to swap in. */
export async function sendMessage(
  apiBase: string,
  widgetId: string,
  token: string,
  conversationId: string,
  content: string,
  attachments: AttachmentRef[] = [],
  clientMessageId?: string,
): Promise<WidgetMessageResult> {
  const out = await request<{
    run_id: string;
    token: string | null;
    message_id?: string;
    disposition?: string;
  }>(
    endpoint(apiBase, widgetId, 'message'),
    {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        'content-type': 'application/json',
        accept: 'application/json',
      },
      body: JSON.stringify({
        conversation_id: conversationId,
        content,
        attachments,
        client_message_id: clientMessageId,
      }),
    },
  );
  return {
    runId: out.run_id,
    token: out.token,
    messageId: out.message_id,
    disposition: out.disposition,
  };
}

/** Withdraw the visitor's own in-flight request. This is the visitor's "stop",
 * and the only authority they have over a parked run — it works whatever the
 * run is waiting on (their own answer, or an operator's tool review), because
 * bailing out of a slow turn is theirs to decide either way. The server
 * re-checks origin and the visitor token, and that the run belongs to this
 * visitor's own conversation, before cancelling. */
export async function cancelRun(
  apiBase: string,
  widgetId: string,
  token: string,
  runId: string,
): Promise<void> {
  await request<unknown>(endpoint(apiBase, widgetId, 'cancel'), {
    method: 'POST',
    headers: {
      authorization: `Bearer ${token}`,
      'content-type': 'application/json',
      accept: 'application/json',
    },
    body: JSON.stringify({ run_id: runId }),
  });
}

/** Upload one file for the chat (P8.7). The file rides as the raw request body
 * (its `Content-Type` is the file's type; `X-Filename` carries the name); the
 * server validates the type/size and secret-scans text before storing, then
 * returns a ref to list on the next `sendMessage`. Surfaces the server's
 * plain-language reject (415/413/422) via `WidgetApiError`. */
export async function uploadFile(
  apiBase: string,
  widgetId: string,
  token: string,
  file: File,
): Promise<AttachmentRef> {
  return request<AttachmentRef>(endpoint(apiBase, widgetId, 'upload'), {
    method: 'POST',
    headers: {
      authorization: `Bearer ${token}`,
      'content-type': file.type || 'application/octet-stream',
      'x-filename': encodeURIComponent(file.name),
      accept: 'application/json',
    },
    body: file,
  });
}

/** L4: trade the `vt_` session token (sent as a header, so never logged) for a
 * one-use, 60-second ticket that opens one run's stream. */
export async function mintStreamTicket(
  apiBase: string,
  widgetId: string,
  token: string,
  runId: string,
): Promise<string> {
  const out = await request<{ ticket: string; expires_in: number }>(
    endpoint(apiBase, widgetId, 'stream-ticket'),
    {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        'content-type': 'application/json',
        accept: 'application/json',
      },
      body: JSON.stringify({ run_id: runId }),
    },
  );
  return out.ticket;
}

/** The `EventSource` URL for a run's §6.10 lifecycle stream. `EventSource`
 * cannot set an `Authorization` header, so a short-lived stream ticket rides
 * in the query string instead of the session token (L4) — what a proxy log
 * keeps is then worth one run, for a minute, once. The browser still sends
 * `Origin`, which the server re-validates. `after` resumes from a prior entry
 * id (a reopen after the ticket was spent; native reconnects use the
 * `Last-Event-ID` header). */
export function streamUrl(
  apiBase: string,
  widgetId: string,
  ticket: string,
  runId: string,
  after?: string | null,
): string {
  const url = new URL(endpoint(apiBase, widgetId, 'stream'));
  url.searchParams.set('ticket', ticket);
  url.searchParams.set('run_id', runId);
  if (after) url.searchParams.set('after', after);
  return url.toString();
}
