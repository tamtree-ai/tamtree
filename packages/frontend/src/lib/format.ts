/**
 * Shared display formatting (plain-language copy per the design
 * conventions — "Today 6:42 PM", "1.8 s", "2 m 04 s", "just now").
 * `now` parameters exist so tests stay deterministic.
 */

export function relativeTime(iso: string, now = Date.now()): string {
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return 'just now';
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
}

export function formatTimestamp(iso: string, now = new Date()): string {
  const when = new Date(iso);
  const time = when.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);
  if (when >= startOfToday) return `Today ${time}`;
  if (when >= startOfYesterday) return `Yesterday ${time}`;
  return `${when.toLocaleDateString()} ${time}`;
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms == null) return '—';
  if (ms < 10_000) return `${(ms / 1000).toFixed(1)} s`;
  const totalSeconds = Math.round(ms / 1000);
  if (totalSeconds < 60) return `${totalSeconds} s`;
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes} m ${String(seconds).padStart(2, '0')} s`;
}

/** Wall-clock duration of a run: start → finish, or start → now while live. */
export function runDurationMs(
  run: { started_at: string | null; completed_at: string | null },
  now = Date.now(),
): number | null {
  if (!run.started_at) return null;
  const end = run.completed_at ? new Date(run.completed_at).getTime() : now;
  return Math.max(0, end - new Date(run.started_at).getTime());
}
