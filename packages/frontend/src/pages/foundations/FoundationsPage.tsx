import { CalloutsSection } from './sections/CalloutsSection';
import { ColorSection } from './sections/ColorSection';
import { ContainersSection } from './sections/ContainersSection';
import { DataSection } from './sections/DataSection';
import { FieldsSection } from './sections/FieldsSection';
import { MetadataSection } from './sections/MetadataSection';
import { NavigationSection } from './sections/NavigationSection';
import { RulesSection } from './sections/RulesSection';
import { ShapeSection } from './sections/ShapeSection';
import { SignalsSection } from './sections/SignalsSection';
import { StatesSection } from './sections/StatesSection';
import { TypeSection } from './sections/TypeSection';

/* Meridian, presented with the product's own components.
 *
 * Every specimen below is the real primitive from `components/ui`, not a copy
 * of its CSS — which is the point. A foundations page built from duplicated
 * markup documents what the system looked like on the day it was written; this
 * one documents what the system *is*, and drifts the moment a primitive does.
 * That makes it a regression surface as much as a reference.
 *
 * Dev-only: mounted behind `import.meta.env.DEV` in App.tsx and AppShell.tsx,
 * so Vite's define substitution folds the branch to `false` at build time and
 * Rollup drops this whole subtree from the production bundle.
 */

const JUMP = [
  ['01', 'Six rules', 'rules'],
  ['02', 'Colour', 'color'],
  ['03', 'Type', 'type'],
  ['04', 'Shape & space', 'shape'],
  ['05', 'Panel · button', 'containers'],
  ['06', 'Fields', 'fields'],
  ['07', 'Signals', 'signals'],
  ['08', 'Data displays', 'data'],
  ['09', 'Navigation', 'nav'],
  ['10', 'Metadata', 'meta'],
  ['11', 'Callouts', 'notes'],
  ['12', 'States', 'states'],
] as const;

const STATS = [
  ['6', 'Rules'],
  ['1', 'Brand hue'],
  ['4', 'Radii'],
  ['6', 'Type steps'],
  ['2', 'Shadows'],
] as const;

export function FoundationsPage() {
  return (
    <div className="px-6 pt-9 pb-16">
      <div className="mx-auto max-w-[1240px]">
        {/* Hero — full-bleed out of the content gutter. */}
        <div className="relative -mx-6 -mt-9 mb-12 overflow-hidden border-b border-line bg-[#0b1120] px-6 py-14 sm:py-20">
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0"
            style={{
              background:
                'radial-gradient(1200px 400px at 100% 0%, rgba(var(--brand-rgb), 0.22), transparent 60%), radial-gradient(800px 320px at 0% 100%, rgba(91, 141, 214, 0.18), transparent 65%)',
            }}
          />
          {/* A single hairline of ember at the foot — the one flourish. */}
          <span
            aria-hidden
            className="absolute inset-x-0 -bottom-px h-0.5 opacity-60"
            style={{
              background:
                'linear-gradient(90deg, transparent, var(--brand) 30%, var(--brand) 70%, transparent)',
            }}
          />
          <div className="relative mx-auto max-w-[1240px]">
            <div className="flex items-center gap-3 text-xs font-bold tracking-[0.14em] text-brand uppercase">
              <span className="h-0.5 w-7 bg-brand" aria-hidden />
              Tamtree design system
            </div>
            <h1 className="mt-4 mb-5 text-[clamp(36px,5.4vw,64px)] leading-[1.02] font-bold tracking-[-0.035em] text-slate-100">
              Meridian
            </h1>
            <p className="max-w-[70ch] text-lg leading-[1.55] text-slate-300">
              Cool, instrument-panel calm: near-neutral slate chrome so that colour, when it
              appears, always means something. One brand hue carries identity and primary action;
              every other hue is reserved for state and is never decorative.
            </p>
            <div className="mt-9 flex flex-wrap gap-x-10 gap-y-6 border-t border-slate-400/20 pt-7">
              {STATS.map(([n, l]) => (
                <div key={l}>
                  <div className="text-[26px] leading-[1.1] font-bold tracking-[-0.02em] tabular-nums text-slate-100">
                    {n}
                  </div>
                  <div className="mt-1 text-[11px] font-semibold tracking-[0.08em] text-slate-400 uppercase">
                    {l}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Jump nav */}
        <nav
          aria-label="Sections"
          className="mb-12 flex flex-wrap items-center gap-2 rounded border border-line bg-surface px-[18px] py-3.5"
        >
          <span className="mr-1.5 text-xs font-bold tracking-[0.1em] text-ink-3 uppercase">
            Jump to
          </span>
          {JUMP.map(([n, label, id]) => (
            <a
              key={id}
              href={`#${id}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-nested px-2.5 py-1 text-sm font-[560] text-ink-2 no-underline transition-colors hover:border-brand hover:bg-brand-soft hover:text-brand-ink"
            >
              <span className="font-bold tabular-nums text-ink-3">{n}</span>
              {label}
            </a>
          ))}
        </nav>

        <RulesSection />
        <ColorSection />
        <TypeSection />
        <ShapeSection />
        <ContainersSection />
        <FieldsSection />
        <SignalsSection />
        <DataSection />
        <NavigationSection />
        <MetadataSection />
        <CalloutsSection />
        <StatesSection />

        <div className="mt-16 flex flex-wrap items-baseline justify-between gap-4 border-t border-line py-10">
          <div className="text-base text-ink-3">
            <strong className="font-semibold text-ink">Meridian</strong> · Tamtree v3.0 · one
            brand, one container, six rules.
          </div>
          <div className="font-mono text-xs text-ink-3">
            src/index.css · components/ui · dev only
          </div>
        </div>
      </div>
    </div>
  );
}
