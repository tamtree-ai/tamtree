/**
 * Manual light/dark override, mirroring the demo's ui.js: stored in
 * localStorage as `tamtree-theme` and applied as `data-theme` on <html>,
 * which the forced-theme CSS blocks in index.css let win over the OS
 * preference. No stored value = follow the system.
 */

import { useCallback, useEffect, useState } from 'react';

const KEY = 'tamtree-theme';

export type Theme = 'light' | 'dark';

function stored(): Theme | null {
  try {
    const value = localStorage.getItem(KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null;
  }
}

function apply(theme: Theme | null) {
  if (theme) document.documentElement.setAttribute('data-theme', theme);
  else document.documentElement.removeAttribute('data-theme');
}

function systemMedia(): MediaQueryList | null {
  return typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-color-scheme: dark)')
    : null;
}

export function currentTheme(): Theme {
  return stored() ?? (systemMedia()?.matches ? 'dark' : 'light');
}

/** Apply any stored override before first render (called from main.tsx). */
export function initTheme() {
  apply(stored());
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const [theme, setTheme] = useState<Theme>(currentTheme);

  useEffect(() => {
    const media = systemMedia();
    if (!media) return;
    const onChange = () => setTheme(currentTheme());
    media.addEventListener('change', onChange);
    return () => media.removeEventListener('change', onChange);
  }, []);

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
