/**
 * Split auth chrome from the demo's login.html: a burnt-orange brand side panel
 * (logo + positioning copy, pinned quote) beside a form panel that centers a
 * 380px column. The side panel drops out below 900px, like the demo. The inline
 * logo is a translucent-white tile — brand-color-agnostic, so it reads on the
 * orange panel unchanged (D8).
 */

import type { ReactNode } from 'react';

function SideLogo() {
  return (
    <svg width="36" height="36" viewBox="0 0 30 30" aria-hidden>
      <rect width="30" height="30" rx="8" fill="rgba(255,255,255,.14)" />
      <path
        d="M15 4.5v14M15 9l-3.6-3M15 9l3.6-3M15 13.5 11 10M15 13.5 19 10M11.5 18.5h7"
        stroke="#fff"
        strokeWidth="1.7"
        strokeLinecap="round"
        fill="none"
      />
      <path d="M15 18.5c-1.2 2-3 3.2-5.2 3.6h10.4c-2.2-.4-4-1.6-5.2-3.6z" fill="#fff" />
    </svg>
  );
}

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen min-[900px]:grid-cols-2">
      <div
        className="hidden flex-col p-14 text-white min-[900px]:flex"
        /* Derived from `--brand`, not from two literals: this gradient was
           `#3f1a06 → #db5210`, the pre-Meridian brand orange, so the one
           full-bleed panel a signed-out visitor sees was the only surface in
           the product still wearing the old colour. `color-mix` keeps the dark
           stop tied to the token, so re-branding is one variable again. */
        style={{
          background:
            'linear-gradient(160deg, color-mix(in oklab, var(--brand) 32%, black), var(--brand) 90%)',
        }}
      >
        <div className="flex items-center gap-3">
          <SideLogo />
          <span className="text-xl font-bold">Tamtree</span>
        </div>
        <div className="mt-auto max-w-[420px] text-lg leading-relaxed">
          <p className="mb-[18px] text-xl leading-[1.35] font-[650]">
            Automations you can trust,
            <br />
            agents you can supervise.
          </p>
          <p className="opacity-85">
            Build workflows and AI agents on one canvas — with guardrails, evaluations, and cost
            controls built in, not bolted on.
          </p>
          <div className="mt-3.5 text-sm opacity-75">
            Open source · Runs anywhere · Your data stays yours
          </div>
        </div>
      </div>

      <div className="flex items-center justify-center bg-page p-10">
        <div className="w-full max-w-[380px]">{children}</div>
      </div>
    </div>
  );
}
