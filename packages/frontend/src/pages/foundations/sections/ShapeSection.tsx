import { FSection, Stage } from '../chrome';

const RADII = [
  { name: 'Badge · input · filter chip · nav', token: '--r-sm', px: 6, cls: 'rounded-sm' },
  { name: 'Button', token: '--r-btn', px: 8, cls: 'rounded-btn' },
  { name: 'Callout · choice · omni', token: '--r', px: 10, cls: 'rounded-md' },
  { name: 'Panel · card · section', token: '--r-lg', px: 14, cls: 'rounded' },
];

const SPACE = [
  { token: '--s1', px: 4 },
  { token: '--s2', px: 8 },
  { token: '--s3', px: 12 },
  { token: '--s4', px: 16 },
  { token: '--s5', px: 24 },
  { token: '--s6', px: 32 },
  { token: '--s7', px: 48 },
  { token: '--s8', px: 64 },
];

export function ShapeSection() {
  return (
    <FSection
      id="shape"
      num="04"
      kicker="Shape & space"
      eyebrow="Geometry"
      title="8pt between components, 4pt inside one."
      lede="Four radii and one rhythm. A button is one step softer than everything else in the small-radius family, because it is the only one you press."
    >
      <div className="grid gap-5 lg:grid-cols-2">
        <Stage>
          <h4 className="mb-4 text-xs font-bold tracking-[0.12em] text-ink-3 uppercase">Radius</h4>
          <div className="flex flex-col gap-4">
            {RADII.map((r) => (
              <div key={r.token} className="flex items-center gap-4">
                <span
                  className={`grid size-14 flex-none place-items-center border border-line-2 bg-surface-2 font-mono text-xs text-ink-3 ${r.cls}`}
                >
                  {r.px}
                </span>
                <span className="text-sm text-ink-2">
                  <b className="font-semibold text-ink">{r.name}</b>
                  <span className="mt-0.5 block font-mono text-xs text-ink-3">
                    {r.token} · {r.px}px
                  </span>
                </span>
              </div>
            ))}
          </div>
        </Stage>

        <Stage>
          <h4 className="mb-4 text-xs font-bold tracking-[0.12em] text-ink-3 uppercase">Space</h4>
          <div className="flex flex-col gap-3">
            {SPACE.map((s) => (
              <div key={s.token} className="flex items-center gap-4">
                <span className="h-3 flex-none rounded-sm bg-brand-soft-2" style={{ width: s.px }} />
                <span className="font-mono text-xs text-ink-3">
                  {s.token} · {s.px}px
                </span>
              </div>
            ))}
          </div>
          <p className="mt-5 border-t border-line pt-4 text-sm leading-[1.55] text-ink-2">
            24px padding inside a panel, 16px between cards, 8px between controls in a row. The 4pt
            steps are for the inside of a single component — the gap between an icon and its label,
            not between two things.
          </p>
        </Stage>
      </div>

      <Stage className="mt-5">
        <h4 className="mb-4 text-xs font-bold tracking-[0.12em] text-ink-3 uppercase">
          Elevation — the whole budget
        </h4>
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="rounded border border-line bg-surface p-5">
            <div className="text-sm font-semibold text-ink">No shadow</div>
            <p className="mt-1 text-xs leading-[1.5] text-ink-3">
              Panels, cards, sections, tables, tiles. Structure is the 1px border.
            </p>
          </div>
          <div className="rounded border border-line bg-surface p-5 shadow-pop">
            <div className="text-sm font-semibold text-ink">shadow-pop</div>
            <p className="mt-1 text-xs leading-[1.5] text-ink-3">
              Dialogs, popovers, menus, drawers, toasts — things that genuinely float.
            </p>
          </div>
          <div className="rounded border border-line bg-surface p-5 shadow-bar">
            <div className="text-sm font-semibold text-ink">shadow-bar</div>
            <p className="mt-1 text-xs leading-[1.5] text-ink-3">
              The sticky save bar, and nothing else. Casts upward.
            </p>
          </div>
        </div>
      </Stage>
    </FSection>
  );
}
