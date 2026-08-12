import {
  BarChart3,
  Circle,
  Columns2,
  RectangleHorizontal,
  Square,
  SquareStack,
  type LucideIcon,
} from 'lucide-react';

import { FSection } from '../chrome';

const RULES: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: Circle,
    title: 'Colour is meaning, never decoration',
    body: 'One brand hue carries identity and primary action. Every other hue is reserved for a state, and a component may not borrow a state hue to look nice.',
  },
  {
    icon: SquareStack,
    title: 'Hairlines carry structure',
    body: 'Panels rest flat with a 1px border. Shadow appears only on popovers, dialogs and the sticky save bar — the things that genuinely float above the page.',
  },
  {
    icon: Square,
    title: 'One container',
    body: 'The panel is the only box. Cards, sections, rails and tables are panels with different insides — no second radius or border to keep in sync.',
  },
  {
    icon: BarChart3,
    title: 'Every figure names its window',
    body: '“3,482 runs” alone is a claim; “3,482 · last 7 days” is a measurement. A zero means we measured zero — never that we don’t know.',
  },
  {
    icon: Columns2,
    title: 'Status is an edge',
    body: 'A 3px left edge lets forty records be scanned for trouble at a glance; the badge is then free to say something the colour cannot.',
  },
  {
    icon: RectangleHorizontal,
    title: 'Buttons carry an icon',
    body: 'The icon is what makes a toolbar scannable without reading it, and what survives a label translated into a language that runs 40% longer.',
  },
];

export function RulesSection() {
  return (
    <FSection
      id="rules"
      num="01"
      kicker="Six rules"
      eyebrow="Principles"
      title="Everything below is downstream of these."
      lede="Six rules, each written once, each defended by everything that follows."
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {RULES.map((rule, i) => (
          <div
            key={rule.title}
            className="relative rounded border border-line bg-surface px-6 pt-7 pb-6 transition-colors hover:border-line-strong"
          >
            <span className="absolute top-[18px] right-[22px] text-xs font-bold tracking-[0.08em] tabular-nums text-ink-3">
              {String(i + 1).padStart(2, '0')}
            </span>
            <span className="mb-4 grid size-10 place-items-center rounded-md bg-brand-soft text-brand-ink">
              <rule.icon size={20} strokeWidth={1.6} aria-hidden />
            </span>
            <h3 className="mb-2 pr-7 text-base font-[640] tracking-[-0.01em] text-ink">
              {rule.title}
            </h3>
            <p className="text-sm leading-[1.55] text-ink-2">{rule.body}</p>
          </div>
        ))}
      </div>
    </FSection>
  );
}
