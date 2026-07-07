import { api } from './api';

export interface Plugin {
  name: string;
  version: string;
  kinds: string[];
  enabled: boolean;
  node_count: number;
  updated_at: string | null;
}

export async function listPlugins(): Promise<{ items: Plugin[] }> {
  return api('/api/plugins');
}

export async function patchPlugin(name: string, enabled: boolean): Promise<Plugin> {
  return api(`/api/plugins/${encodeURIComponent(name)}`, {
    method: 'PATCH',
    body: { enabled },
  });
}
