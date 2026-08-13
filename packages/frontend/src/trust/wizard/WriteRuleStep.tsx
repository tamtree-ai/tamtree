import { Field, Input, Label, Textarea } from '../../components/ui';
import { EnforcementPicker } from '../EnforcementPicker';
import { useSession } from '../../lib/session';
import type { RuleForm } from './AddRuleWizard';

export function WriteRuleStep({
  form,
  onChange,
}: {
  form: RuleForm;
  onChange: (form: RuleForm) => void;
}) {
  const { data: session } = useSession();
  const canGovern = session?.role === 'owner' || session?.role === 'admin';

  return (
    <div className="grid gap-4">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="wizard-rule-name">Name</Label>
        <Input
          id="wizard-rule-name"
          autoFocus
          placeholder="e.g. Refund promises"
          value={form.name}
          onChange={(event) => onChange({ ...form, name: event.target.value })}
        />
      </div>

      <EnforcementPicker
        value={form.enforcement}
        canGovern={canGovern}
        onChange={(enforcement) => onChange({ ...form, enforcement })}
      />

      <Field htmlFor="wizard-rule-content" label="Rule text">
        {(field) => (
          <Textarea
            {...field}
            rows={10}
            placeholder="Write your rule in markdown — every agent reads this before every reply…"
            value={form.contentMd}
            onChange={(event) => onChange({ ...form, contentMd: event.target.value })}
            className="font-mono"
          />
        )}
      </Field>
    </div>
  );
}
