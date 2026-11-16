/**
 * Light / dark / match-the-system theme.
 *
 * Two things are stored in localStorage. `tamtree-theme` is the *resolved*
 * theme (`light` | `dark`): index.html reads it inline before first paint, so
 * a reload never flashes the wrong one. `tamtree-theme-choice` is what the
 * user picked, which may be `system`. Both are a cache: the choice of record
 * lives on the account (`preferences.theme`), and `adoptAccountTheme` makes
 * the account's value win once the session loads, so the theme follows the
 * user to another browser.
 *
 * No stored choice = dark (the default theme); the OS is consulted only when
 * the user picks `system`.
 */

import { useCallback, useSyncExternalStore } from 'react';

const RESOLVED_KEY = 'tamtree-theme';
const CHOICE_KEY = 'tamtree-theme-choice';

export type Theme = 'light' | 'dark';
export type ThemeChoice = Theme | 'system';

export const DEFAULT_THEME: Theme = 'dark';

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // storage unavailable: the attribute still flips for this page view
  }
}

function systemTheme(): Theme {
  return typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: light)').matches
    ? 'light'
    : 'dark';
}

export function isThemeChoice(value: unknown): value is ThemeChoice {
  return value === 'light' || value === 'dark' || value === 'system';
}

export function currentChoice(): ThemeChoice {
  const choice = read(CHOICE_KEY);
  if (isThemeChoice(choice)) return choice;
  // Before `system` existed only the resolved key was written.
  const legacy = read(RESOLVED_KEY);
  return legacy === 'light' || legacy === 'dark' ? legacy : DEFAULT_THEME;
}

export function resolveTheme(choice: ThemeChoice): Theme {
  return choice === 'system' ? systemTheme() : choice;
}

export function currentTheme(): Theme {
  return resolveTheme(currentChoice());
}

const listeners = new Set<() => void>();

function apply(choice: ThemeChoice) {
  const theme = resolveTheme(choice);
  document.documentElement.setAttribute('data-theme', theme);
  write(RESOLVED_KEY, theme);
  listeners.forEach((listener) => listener());
}

/** Pick a theme for this browser. Saving it to the account is the caller's
 *  job (`saveThemeChoice` in lib/account.ts). */
export function setThemeChoice(choice: ThemeChoice) {
  write(CHOICE_KEY, choice);
  apply(choice);
}

/** The account's stored theme wins over this browser's cached one. A null
 *  account value means the user never chose, so the browser keeps its own. */
export function adoptAccountTheme(accountTheme: unknown) {
  if (isThemeChoice(accountTheme) && accountTheme !== currentChoice()) {
    setThemeChoice(accountTheme);
  }
}

/** Apply the stored choice before first render (called from main.tsx), and
 *  follow the OS while the choice is `system`. */
export function initTheme() {
  apply(currentChoice());
  if (typeof window.matchMedia === 'function') {
    window
      .matchMedia('(prefers-color-scheme: light)')
      .addEventListener?.('change', () => {
        if (currentChoice() === 'system') apply('system');
      });
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useTheme(): {
  theme: Theme;
  choice: ThemeChoice;
  toggle: () => ThemeChoice;
  setChoice: (choice: ThemeChoice) => void;
} {
  // One snapshot string so every consumer re-renders together.
  const snapshot = useSyncExternalStore(
    subscribe,
    () => `${currentChoice()}:${currentTheme()}`,
  );
  const [choice, theme] = snapshot.split(':') as [ThemeChoice, Theme];

  /** Flip to the opposite of what is showing; returns the new choice so the
   *  caller can save it to the account. */
  const toggle = useCallback((): ThemeChoice => {
    const next: Theme = currentTheme() === 'dark' ? 'light' : 'dark';
    setThemeChoice(next);
    return next;
  }, []);

  return { theme, choice, toggle, setChoice: setThemeChoice };
}
