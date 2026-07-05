import { describe, expect, it } from 'vitest';
import { WIDGET_VERSION, mount } from './index';

describe('widget stub', () => {
  it('exposes a version', () => {
    expect(WIDGET_VERSION).toBe('0.1.0-dev.0');
  });

  it('exposes a mount entry point', () => {
    expect(typeof mount).toBe('function');
  });
});
