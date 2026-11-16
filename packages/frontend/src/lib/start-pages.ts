/**
 * Where the studio opens after sign-in and after a workspace switch
 * (user-profile). The account stores a *key*, never a path — the server
 * accepts only these keys (`profile.START_PAGES`), so the setting cannot hold
 * a URL — and this file is the one place a key becomes a route.
 */

export const START_PAGES = [
  { key: 'dashboard', path: '/dashboard', label: 'Home' },
  { key: 'flows', path: '/flows', label: 'Flows' },
  { key: 'runs', path: '/runs', label: 'Runs' },
  { key: 'agents', path: '/agents', label: 'Agents' },
  { key: 'knowledge', path: '/knowledge', label: 'Knowledge' },
  { key: 'assets', path: '/assets', label: 'Assets' },
] as const;

export type StartPageKey = (typeof START_PAGES)[number]['key'];

export const DEFAULT_START_PATH = '/dashboard';

/** The signed-in user's landing route. An unknown or missing key (an older
 *  build's value, a session that predates the setting) falls back to Home. */
export function startPath(
  user: { preferences?: { start_page?: string } | null } | null | undefined,
): string {
  const key = user?.preferences?.start_page;
  return START_PAGES.find((page) => page.key === key)?.path ?? DEFAULT_START_PATH;
}
