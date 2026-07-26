import { cn } from '../../lib/utils';

export type WizardKind = 'write_rule' | 'turn_on_check';

const CHOICES: { value: WizardKind; icon: string; title: string; blurb: string }[] = [
  {
    value: 'write_rule',
    icon: '📝',
    title: 'Write a rule',
    blurb:
      'A rule in plain language, checked against every reply — tone, promises, things your AI should never say.',
  },
  {
    value: 'turn_on_check',
    icon: '🛡️',
    title: 'Turn on a check',
    blurb:
      'One of the built-in automatic checks — personal data, prompt tricks, and more. Nothing to write.',
  },
];

export function KindStep({
  value,
  onChange,
}: {
  value: WizardKind | null;
  onChange: (value: WizardKind) => void;
}) {
  return (
    <div role="radiogroup" aria-label="What kind of rule?" className="grid gap-3 sm:grid-cols-2">
      {CHOICES.map((choice) => {
        const selected = value === choice.value;
        return (
          <button
            key={choice.value}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(choice.value)}
            className={cn(
              'rounded-[12px] border p-4 text-left transition-colors',
              selected ? 'border-brand bg-brand-soft' : 'border-hairline-2 bg-surface hover:bg-hover',
            )}
          >
            <span className="text-[15px] font-semibold text-ink">
              <span aria-hidden>{choice.icon}</span> {choice.title}
            </span>
            <span className="mt-1.5 block text-[12.5px] text-ink-3">{choice.blurb}</span>
          </button>
        );
      })}
    </div>
  );
}
