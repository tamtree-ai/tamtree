import { Ban, CheckCircle2, Info, TriangleAlert, type LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/**
 * A3: one box, four tones, used app-wide — not `/trust`-only. Tone answers
 * "does the reader have to act", not just "how bad is this":
 *   info    — explains, no action
 *   success — confirms, no action
 *   warning — degraded, look when you can
 *   error   — broken or unsafe, act now
 * Matches the mockup's `.notice`/`.n-*` classes 1:1
 * (`changes/2026-07-26-trust-experience-uplift/mockups/trust-redesign.html`).
 */
export type NoticeTone = 'info' | 'success' | 'warning' | 'error';

const TONE_ICON: Record<NoticeTone, LucideIcon> = {
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
  error: Ban,
};

const TONE_BOX: Record<NoticeTone, string> = {
  info: 'bg-running-soft border-[color-mix(in_srgb,var(--running)_22%,transparent)]',
  success: 'bg-good-soft border-[color-mix(in_srgb,var(--good)_22%,transparent)]',
  warning: 'bg-warning-soft border-[color-mix(in_srgb,var(--warning)_34%,transparent)]',
  error: 'bg-critical-soft border-[color-mix(in_srgb,var(--critical)_30%,transparent)]',
};

const TONE_INK: Record<NoticeTone, string> = {
  info: 'text-running-ink',
  success: 'text-good-ink',
  warning: 'text-warning-ink',
  error: 'text-critical-ink',
};

export interface NoticeProps {
  tone: NoticeTone;
  title: ReactNode;
  children?: ReactNode;
  /** Overrides the tone's default icon (e.g. a more specific glyph for what
   * actually happened) — the tone's color still applies. */
  icon?: LucideIcon;
  /** Buttons/links, rendered in a row under the body. */
  actions?: ReactNode;
  className?: string;
}

export function Notice({ tone, title, children, icon, actions, className }: NoticeProps) {
  const Icon = icon ?? TONE_ICON[tone];
  const ink = TONE_INK[tone];
  return (
    <div
      role={tone === 'error' || tone === 'warning' ? 'alert' : 'status'}
      className={cn('flex gap-[11px] rounded-[11px] border px-[15px] py-[13px]', TONE_BOX[tone], className)}
    >
      <Icon aria-hidden size={20} strokeWidth={2} className={cn('mt-0.5 shrink-0', ink)} />
      <div className="min-w-0 flex-1">
        <div className={cn('text-[13px] font-semibold', ink)}>{title}</div>
        {children && <div className="mt-[3px] text-[12.5px] text-ink-2">{children}</div>}
        {actions && <div className="mt-[9px] flex flex-wrap items-center gap-3.5">{actions}</div>}
      </div>
    </div>
  );
}
