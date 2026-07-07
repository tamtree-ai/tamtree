/**
 * Studio API client for the session-authenticated `/api` surface (§11.1).
 *
 * - Cookies ride along (`credentials: same-origin`); never used for `/v1`.
 * - Every state-changing request carries `X-Tamtree-Client: studio` — its
 *   presence forces a CORS preflight, which SameSite=Lax plus the locked
 *   CORS origin then protects (SEC-A4).
 * - §11.1 error envelopes parse into a typed `ApiError`.
 */

export interface ApiErrorBody {
  code: string;
  message: string;
  detail?: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail?: unknown;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message);
    this.status = status;
    this.code = body.code;
    this.detail = body.detail;
  }
}

/** Plain-language copy when P4.9 rejects a new run at the budget gate. */
export const BUDGET_EXCEEDED_MESSAGE = 'Monthly budget reached';

export function runTriggerErrorMessage(cause: unknown): string {
  if (cause instanceof ApiError && cause.code === 'budget_exceeded') {
    return BUDGET_EXCEEDED_MESSAGE;
  }
  return cause instanceof Error ? cause.message : 'Something went wrong.';
}

const MUTATING = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const method = options.method ?? 'GET';
  const headers: Record<string, string> = {};
  if (MUTATING.has(method)) headers['X-Tamtree-Client'] = 'studio';
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';

  const response = await fetch(path, {
    method,
    headers,
    credentials: 'same-origin',
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  if (!response.ok) {
    let body: ApiErrorBody = { code: 'internal', message: response.statusText };
    try {
      const parsed = (await response.json()) as { error?: ApiErrorBody };
      if (parsed.error?.code) body = parsed.error;
    } catch {
      // non-JSON error body: keep the status-text fallback
    }
    throw new ApiError(response.status, body);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
