import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { adoptAccountTheme, currentChoice, currentTheme, setThemeChoice } from './theme';

function stubSystem(light: boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => ({ matches: light, addEventListener: vi.fn(), removeEventListener: vi.fn() })),
  );
}

describe('theme', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
  });
  afterEach(() => vi.unstubAllGlobals());

  it('defaults to dark with nothing stored', () => {
    expect(currentChoice()).toBe('dark');
    expect(currentTheme()).toBe('dark');
  });

  it('reads a choice stored before `system` existed', () => {
    localStorage.setItem('tamtree-theme', 'light');
    expect(currentChoice()).toBe('light');
  });

  it('stores the choice and the resolved theme the first-paint script reads', () => {
    stubSystem(true);
    setThemeChoice('system');
    expect(currentChoice()).toBe('system');
    expect(localStorage.getItem('tamtree-theme')).toBe('light');
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  });

  it('the account’s theme wins; no account choice leaves the browser alone', () => {
    setThemeChoice('dark');
    adoptAccountTheme(null);
    expect(currentChoice()).toBe('dark');
    adoptAccountTheme('light');
    expect(currentChoice()).toBe('light');
    adoptAccountTheme('neon');
    expect(currentChoice()).toBe('light');
  });
});
