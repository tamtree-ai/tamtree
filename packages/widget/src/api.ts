import type { WidgetConfig } from './types';

export class WidgetApiError extends Error {}

/** Fetch a widget's public display config. Throws `WidgetApiError` on a
 * missing/inactive widget (404) or any non-2xx response. */
export async function fetchConfig(apiBase: string, widgetId: string): Promise<WidgetConfig> {
  const url = `${apiBase}/v1/widgets/${encodeURIComponent(widgetId)}/config`;
  let response: Response;
  try {
    response = await fetch(url, { headers: { accept: 'application/json' } });
  } catch (cause) {
    throw new WidgetApiError(`could not reach the Tamtree API at ${apiBase}`, { cause });
  }
  if (!response.ok) {
    throw new WidgetApiError(`widget config request failed (${response.status})`);
  }
  return (await response.json()) as WidgetConfig;
}
