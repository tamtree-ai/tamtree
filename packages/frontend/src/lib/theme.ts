/**
 * Light/dark theme, mirroring the demo's ui.js: the user's choice is stored
 * in localStorage as `tamtree-theme` and applied as `data-theme` on <html>,
 * which the forced-theme CSS blocks in index.css let win over the OS
 * preference. No stored value = dark (the default theme); the OS preference
 * is not consulted. index.html sets the same attribute inline before first
 * paint so a light-OS browser does not flash light.
 */

import { useCallback, useState } from 'react';

const KEY = 'tamtree-theme';

export type Theme = 'light' | 'dark';

export const DEFAULT_THEME: Theme = 'dark';

function stored(): Theme | null {
  try {
    const value = localStorage.getItem(KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null;
  }
}

function apply(theme: Theme) {
  document.documentElement.setAttribute('data-theme', theme);
}

export function currentTheme(): Theme {
  return stored() ?? DEFAULT_THEME;
}

/** Apply the stored choice, or the default, before first render (called from main.tsx). */
export function initTheme() {
  apply(currentTheme());
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const [theme, setTheme] = useState<Theme>(currentTheme);

  const toggle = useCallback(() => {
    const next: Theme = currentTheme() === 'dark' ? 'light' : 'dark';
    try {
      localStorage.setItem(KEY, next);
    } catch {
      // storage unavailable: the attribute still flips for this page view
    }
    apply(next);
    setTheme(next);
  }, []);

  return { theme, toggle };
}
