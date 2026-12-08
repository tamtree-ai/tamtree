import { describe, expect, it } from 'vitest';

import * as ui from '../components/ui';
import * as ext from './index';

describe('the editor extension surface', () => {
  it('carries the API client, its error, the session hooks and the shared helpers', () => {
    expect(typeof ext.api).toBe('function');
    expect(typeof ext.ApiError).toBe('function');
    expect(typeof ext.useSession).toBe('function');
    expect(typeof ext.useEdition).toBe('function');
    expect(typeof ext.hasFeature).toBe('function');
    expect(typeof ext.useCan).toBe('function');
    expect(typeof ext.formatDateTime).toBe('function');
    expect(typeof ext.listCredentials).toBe('function');
  });

  it('re-exports every design-system primitive unchanged', () => {
    const surface = ext as Record<string, unknown>;
    for (const [name, value] of Object.entries(ui)) {
      expect(surface[name], name).toBe(value);
    }
  });
});
