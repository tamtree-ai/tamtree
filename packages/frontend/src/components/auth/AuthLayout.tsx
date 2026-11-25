/**
 * Split auth chrome from the demo's login.html: a burnt-orange brand side panel
 * (logo + positioning copy, pinned quote) beside a form panel that centers a
 * 380px column. The side panel drops out below 900px, like the demo. The mark
 * is the translucent-white `glass` tile, so it reads on the orange panel.
 */

import type { ReactNode } from 'react';

import { TamtreeMark } from '../brand/TamtreeMark';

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
          <TamtreeMark size={36} variant="glass" />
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
            Free to self-host · Runs anywhere · Your data stays yours
          </div>
        </div>
      </div>

      <div className="flex items-center justify-center bg-page p-10">
        <div className="w-full max-w-[380px]">{children}</div>
      </div>
    </div>
  );
}
