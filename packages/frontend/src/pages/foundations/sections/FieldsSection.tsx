import { useState } from 'react';

import { Choice, Input, Label, Switch, fieldClass } from '../../../components/ui';
import { FSection, Stage } from '../chrome';

export function FieldsSection() {
  const [runtime, setRuntime] = useState('managed');
  const [autonomous, setAutonomous] = useState(false);

  return (
    <FSection
      id="fields"
      num="06"
      kicker="Fields"
      eyebrow="Input"
      title="Label above, hint below, error replaces the hint."
      lede="The error takes the hint's place rather than appearing beneath it, so a form never reflows as you fill it in."
    >
      <div className="grid gap-6 lg:grid-cols-2">
        <Stage tint>
          <div className="flex flex-col gap-[18px]">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="f-name">Agent name</Label>
              <Input id="f-name" defaultValue="Refund Assistant" />
              <span className="text-xs text-ink-3">Shown wherever this agent appears.</span>
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="f-slug">
                Slug <span className="text-danger">*</span>
              </Label>
              <Input id="f-slug" aria-invalid defaultValue="refund assistant" />
              <span className="text-xs text-danger-ink">
                Slugs can’t contain spaces — try “refund-assistant”.
              </span>
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="f-inst">Instructions</Label>
              <textarea id="f-inst" className={`${fieldClass} min-h-[84px] leading-[1.55]`} defaultValue="Answer billing questions from the help centre. Hand anything about a refund to a person." />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="f-off">Disabled</Label>
              <Input id="f-off" disabled defaultValue="Managed by your workspace policy" />
            </div>
          </div>
        </Stage>

        <Stage tint>
          <div className="flex flex-col gap-[18px]">
            <div className="flex flex-col gap-2.5">
              <Label>Runtime</Label>
              <Choice
                checked={runtime === 'managed'}
                onSelect={() => setRuntime('managed')}
                name="Managed"
                description="We run it. Nothing to install, and the executor updates itself."
              />
              <Choice
                checked={runtime === 'byo'}
                onSelect={() => setRuntime('byo')}
                name="Bring your own"
                description="Runs on your infrastructure, so data never leaves your network."
              />
            </div>

            <div className="flex items-start gap-3 border-t border-line pt-[18px]">
              <Switch
                id="f-auto"
                checked={autonomous}
                onCheckedChange={setAutonomous}
                aria-label="Run without asking"
              />
              <span className="min-w-0">
                <span className="block text-sm font-[560] text-ink">Run without asking</span>
                <span className="mt-0.5 block text-xs leading-[1.45] text-ink-3">
                  Side-effecting tools run unattended. Off means a person approves each one.
                </span>
              </span>
            </div>
          </div>
        </Stage>
      </div>
    </FSection>
  );
}
