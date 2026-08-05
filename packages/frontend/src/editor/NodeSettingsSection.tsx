/**
 * Error handling and retries — the first UI `NodeSettings` has ever had.
 *
 * `retry_on_fail`, `max_retries`, `on_error` and `timeout_s` are in the §17.10
 * schema, are honoured by the executor, and round-trip through save and
 * publish. Until now the only way to set them was to hand-edit the definition,
 * so in practice every step in the product ran with the defaults — a flow
 * whose third step hits a flaky API had no way, in the UI, to say "try twice
 * more before you give up".
 *
 * It lives under Advanced because that is exactly what it is: not what a step
 * does, but what happens when it doesn't. `on_error` is the one that changes
 * the shape of the graph (`error_output` adds a second output port), so it
 * says so in words rather than leaving the user to notice a port appear.
 *
 * The controls are the panel's own (`SelectControl`, `Switch`, `CONTROL_CLASS`)
 * driven by synthetic `ParamField`s, so this section is indistinguishable from
 * a manifest-declared one — these settings are no less real than a param, and
 * a second visual vocabulary here would imply they were.
 */

import { SelectControl } from '../components/fields/paramFields';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { CONTROL_CLASS } from './controls';
import type { NodeSettings, ParamField } from './types';

const ON_ERROR_FIELD: ParamField = {
  name: 'on_error',
  label: 'When it fails anyway',
  type: 'options',
  options: [
    { value: 'stop', label: 'Stop the run' },
    { value: 'continue', label: 'Carry on to the next step' },
    { value: 'error_output', label: 'Send it down the error output' },
  ],
};

const ON_ERROR_HINT: Record<NodeSettings['on_error'], string> = {
  stop: 'The run fails here. The safe default.',
  continue: 'The failure is recorded, and the flow keeps going.',
  error_output: 'Adds a second output on this step that you can wire to a handler.',
};

export interface NodeSettingsSectionProps {
  settings: NodeSettings;
  onChange: (patch: Partial<NodeSettings>) => void;
}

export function NodeSettingsSection({ settings, onChange }: NodeSettingsSectionProps) {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <span className="min-w-0">
          <Label htmlFor="node-retry">Retry if it fails</Label>
          <span className="mt-0.5 block text-[12px] text-ink-3">
            Worth turning on for anything that calls someone else’s API.
          </span>
        </span>
        <Switch
          id="node-retry"
          checked={settings.retry_on_fail}
          onCheckedChange={(checked) => onChange({ retry_on_fail: checked })}
          aria-label="Retry if it fails"
        />
      </div>

      {/* Only meaningful once retries are on. Hand-gated because these are not
          manifest fields — the same shape as `display_options.show`, which is
          what puts a gated *param* under Advanced in the first place. */}
      {settings.retry_on_fail && (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="node-max-retries">How many times</Label>
          <input
            id="node-max-retries"
            type="number"
            min={1}
            max={10}
            value={settings.max_retries}
            onChange={(event) => {
              const next = Number(event.target.value);
              // Zero retries means "don't retry", which is what the switch
              // above already says — clamping stops the two contradicting.
              if (Number.isFinite(next)) onChange({ max_retries: Math.min(10, Math.max(1, next)) });
            }}
            className={`${CONTROL_CLASS} w-24`}
          />
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <Label>{ON_ERROR_FIELD.label}</Label>
        <SelectControl
          field={ON_ERROR_FIELD}
          value={settings.on_error}
          onChange={(value) => onChange({ on_error: value as NodeSettings['on_error'] })}
        />
        <p className="text-[12px] text-ink-3">{ON_ERROR_HINT[settings.on_error]}</p>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="node-timeout">Give up after</Label>
        <div className="flex items-center gap-2">
          <input
            id="node-timeout"
            type="number"
            min={1}
            placeholder="no limit"
            value={settings.timeout_s ?? ''}
            onChange={(event) => {
              const raw = event.target.value.trim();
              // Empty is a real, distinct state — "no limit", not zero seconds.
              const next = raw === '' ? null : Number(raw);
              onChange({
                timeout_s: next !== null && Number.isFinite(next) && next > 0 ? next : null,
              });
            }}
            className={`${CONTROL_CLASS} w-24`}
          />
          <span className="text-[12px] text-ink-3">seconds</span>
        </div>
        <p className="text-[12px] text-ink-3">Leave it empty to let the step take as long as it needs.</p>
      </div>
    </div>
  );
}
