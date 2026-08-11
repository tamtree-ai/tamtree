import { useEffect, useState } from 'react';

import { useToast } from '../../../components/ui';
import { FSection, StageNote } from '../chrome';

/* The swatches read their own values off the document at run time rather than
   hardcoding hex. A foundations page that repeats the palette by hand is a
   second source of truth, and it is always the one that goes stale — this one
   cannot disagree with index.css because it is reading index.css. */
function useTokenValues(names: readonly string[]): Record<string, string> {
  const [values, setValues] = useState<Record<string, string>>({});
  useEffect(() => {
    const style = getComputedStyle(document.documentElement);
    setValues(
      Object.fromEntries(names.map((n) => [n, style.getPropertyValue(n).trim()])),
    );
    // Re-read when the theme flips: the same token names, different values.
    const observer = new MutationObserver(() => {
      const next = getComputedStyle(document.documentElement);
      setValues(
        Object.fromEntries(names.map((n) => [n, next.getPropertyValue(n).trim()])),
      );
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme'],
    });
    return () => observer.disconnect();
  }, [names]);
  return values;
}

interface Group {
  label: string;
  note: string;
  swatches: { token: string; name: string; role: string; dark?: boolean; wide?: boolean }[];
}

const GROUPS: Group[] = [
  {
    label: 'Brand',
    note: 'One hue. Identity and primary action.',
    swatches: [
      {
        token: '--brand',
        name: 'Brand · ember',
        role: 'Primary buttons, links, active states, focus rings. Never decorative.',
        dark: true,
        wide: true,
      },
      { token: '--brand-soft', name: 'Brand soft', role: 'Active nav wash, brand badges.' },
      { token: '--brand-ring', name: 'Brand ring', role: 'The 3px focus halo.' },
    ],
  },
  {
    label: 'Chrome & ink',
    note: 'Blue-slate. Cool enough to sit under orange.',
    swatches: [
      { token: '--page', name: 'Page', role: 'The ground everything sits on.' },
      { token: '--surface', name: 'Surface', role: 'Panels, cards, fields.' },
      { token: '--surface-2', name: 'Surface 2', role: 'Hover, meter tracks, icon tiles.' },
      { token: '--ink', name: 'Ink', role: 'Headings.', dark: true },
      { token: '--ink-2', name: 'Ink 2', role: 'Body and nav labels.', dark: true },
      { token: '--ink-3', name: 'Ink 3', role: 'Captions, micro-labels, icons.', dark: true },
      { token: '--line', name: 'Line', role: 'Panel edges and dividers only.' },
      { token: '--line-2', name: 'Line 2', role: 'Form controls and buttons — held to 3:1.' },
      { token: '--line-strong', name: 'Line strong', role: 'Hover borders, switch tracks.' },
    ],
  },
  {
    label: 'State',
    note: 'One colour per state — text, border, dot, edge and meter alike.',
    swatches: [
      { token: '--good', name: 'Good', role: 'Healthy, passed, succeeded.' },
      { token: '--warn', name: 'Warn', role: 'Degraded — look when you can.' },
      { token: '--danger', name: 'Danger', role: 'Broken or unsafe — act now.' },
      { token: '--running', name: 'Running', role: 'In flight.' },
      { token: '--live', name: 'Live', role: 'Happening right now. Never a success colour.' },
      { token: '--neutral-ink', name: 'Neutral', role: 'No state to report.' },
    ],
  },
  {
    label: 'Data series',
    note: 'Categorical, CVD-checked, none competes with the brand.',
    swatches: [1, 2, 3, 4, 5].map((n) => ({
      token: `--series-${n}`,
      name: `Series ${n}`,
      role: '',
    })),
  },
];

const ALL_TOKENS = GROUPS.flatMap((g) => g.swatches.map((s) => s.token));

export function ColorSection() {
  const values = useTokenValues(ALL_TOKENS);
  const { toast } = useToast();

  return (
    <FSection
      id="color"
      num="02"
      kicker="Colour"
      eyebrow="Palette"
      title="Every hue has a job."
      lede="Try the theme toggle in the command bar — every pair below holds in both light and dark. Values are read live from the document, so this page cannot disagree with the stylesheet. Click a swatch to copy."
    >
      {GROUPS.map((group) => (
        <div key={group.label} className="mt-8 first:mt-0">
          <div className="mb-4 flex items-baseline gap-3.5">
            <h3 className="text-sm font-bold tracking-[0.12em] text-ink-2 uppercase">
              {group.label}
            </h3>
            <span className="h-px flex-1 bg-line" />
            <span className="text-xs text-ink-3">{group.note}</span>
          </div>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(180px,1fr))] gap-3.5">
            {group.swatches.map((s) => (
              <button
                key={s.token}
                type="button"
                onClick={() => {
                  void navigator.clipboard?.writeText(values[s.token] ?? s.token);
                  toast(`Copied ${values[s.token] ?? s.token}`);
                }}
                className={`overflow-hidden rounded border border-line bg-surface text-left transition-colors hover:border-line-strong ${
                  s.wide ? 'sm:col-span-2' : ''
                }`}
              >
                <span
                  className={`relative block ${s.wide ? 'h-[124px]' : 'h-[84px]'}`}
                  style={{ background: `var(${s.token})` }}
                >
                  <span
                    className={`absolute top-2.5 right-2.5 rounded-sm px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                      s.dark ? 'bg-slate-900/65 text-white' : 'bg-white/90 text-ink'
                    }`}
                  >
                    {values[s.token] || '—'}
                  </span>
                </span>
                <span className="block border-t border-line px-3.5 py-3">
                  <span className="block text-sm font-semibold text-ink">{s.name}</span>
                  <span className="mt-0.5 block font-mono text-xs text-ink-3">{s.token}</span>
                  {s.role && (
                    <span className="mt-1.5 block text-xs leading-[1.4] text-ink-3">{s.role}</span>
                  )}
                </span>
              </button>
            ))}
          </div>
        </div>
      ))}

      <StageNote>
        <strong className="font-[640] text-ink">On the state inks.</strong> They are softened to
        match the reference and measure roughly 3.1–4.1:1 on their own tint, where AA asks 4.5:1
        for the 11px badge text they carry. That is an eyes-open exception, recorded here so
        nobody has to rediscover it. The lever to buy AA back is not colour: badge text at
        18.66px bold would qualify for the large-text 3:1 threshold, and every value already
        clears that. The bare hues are checked separately against <code>--surface-2</code> for
        the non-text job they do (dots, edges, meter fills) and all clear 1.4.11’s 3:1.
      </StageNote>
    </FSection>
  );
}
