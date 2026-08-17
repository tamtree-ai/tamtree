/**
 * The model-profile form's fields — shared by `/models/new`, `/models/:id` and
 * `NewModelProfileDrawer`, so the three cannot drift. The drawer only ever
 * uses the create path (a drawer has no notion of "editing" a profile you
 * didn't open from), which is what `editingName` marks.
 *
 * Every row is a `Field`: it owns the label, the hint and the wiring between
 * them, which a bare `Label` + control pair left to each caller to remember.
 */

import { Field, Input, Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui';
import { PROVIDERS, providerFor } from '../../lib/model-providers';
import {
  MODALITIES,
  MODALITY_HINT,
  MODALITY_LABEL,
  type ModelProfile,
  type ModelProfileCreate,
  type Modality,
} from '../../lib/models';

/** Per-provider hint for the free-text Model field — the id format differs
 * enough between providers that one generic example misleads. OpenRouter is
 * the one users reliably get wrong: it wants the `vendor/model` id, not the
 * bare model name. */
const MODEL_PLACEHOLDERS: Record<string, string> = {
  bedrock: 'e.g. us.anthropic.claude-sonnet-4-5-20250929-v1:0',
  openrouter: 'e.g. anthropic/claude-sonnet-4.5 — vendor/model, from openrouter.ai/models',
};
const DEFAULT_MODEL_PLACEHOLDER = 'e.g. claude-sonnet-5';

export const EMPTY_MODEL_PROFILE_FORM = {
  name: '',
  provider: 'anthropic',
  modality: 'chat',
  model: '',
  apiKey: '',
  baseUrl: '',
  region: '',
  awsAccessKeyId: '',
  awsSecretAccessKey: '',
  awsSessionToken: '',
};

export type ModelProfileFormState = typeof EMPTY_MODEL_PROFILE_FORM;

export function modelProfileFormCanSave(form: ModelProfileFormState): boolean {
  return form.name.trim() !== '' && form.model.trim() !== '';
}

/**
 * Build the request body shared by create and update. A Bedrock profile with
 * an access key brings per-workspace SigV4 creds (stored encrypted); left
 * empty it falls back to the worker's AWS credential chain. Region is the
 * only param that ever rides in plaintext `params` — the secrets go in
 * `aws_credential`. On an update, blank credential fields simply aren't
 * sent, so the stored key is kept.
 */
export function composeModelProfileBody(form: ModelProfileFormState): ModelProfileCreate {
  const isBedrock = form.provider === 'bedrock';
  const awsCredential =
    isBedrock && form.awsAccessKeyId.trim()
      ? {
          aws_access_key_id: form.awsAccessKeyId.trim(),
          aws_secret_access_key: form.awsSecretAccessKey.trim(),
          ...(form.awsSessionToken.trim() ? { aws_session_token: form.awsSessionToken.trim() } : {}),
          ...(form.region.trim() ? { aws_region_name: form.region.trim() } : {}),
        }
      : null;
  return {
    name: form.name.trim(),
    provider: form.provider,
    modality: form.modality,
    model: form.model.trim(),
    params: isBedrock
      ? form.region.trim()
        ? { aws_region_name: form.region.trim() }
        : {}
      : form.baseUrl.trim()
        ? { base_url: form.baseUrl.trim() }
        : {},
    ...(awsCredential
      ? { aws_credential: awsCredential }
      : form.apiKey.trim()
        ? { api_key: form.apiKey.trim() }
        : {}),
  };
}

/** Prefill the form from an existing profile. Credential fields stay blank —
 * the stored key is kept unless the user retypes one. */
export function modelProfileFormFromProfile(profile: ModelProfile): ModelProfileFormState {
  const params = profile.params ?? {};
  return {
    name: profile.name,
    provider: profile.provider,
    modality: profile.modality || 'chat',
    model: profile.model,
    apiKey: '',
    baseUrl: typeof params.base_url === 'string' ? params.base_url : '',
    region: typeof params.aws_region_name === 'string' ? params.aws_region_name : '',
    awsAccessKeyId: '',
    awsSecretAccessKey: '',
    awsSessionToken: '',
  };
}

export function ModelProfileFields({
  formId,
  form,
  onChange,
  onSubmit,
  error,
  editingName,
}: {
  formId: string;
  form: ModelProfileFormState;
  onChange: (form: ModelProfileFormState) => void;
  onSubmit: () => void;
  error?: string | null;
  /** Set while editing an existing profile — shows the "leave blank to keep
   *  the saved key" note `ModelsPage` shows today. `NewModelProfileDrawer`
   *  never sets this. */
  editingName?: string;
}) {
  const provider = providerFor(form.provider);
  const isBedrock = form.provider === 'bedrock';
  const modelPlaceholder = MODEL_PLACEHOLDERS[form.provider] ?? DEFAULT_MODEL_PLACEHOLDER;

  return (
    <form
      id={formId}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      {editingName && (
        <p className="mb-4 text-sm text-ink-2">
          Editing <span className="font-medium text-ink">{editingName}</span>. Leave the
          credential fields blank to keep the saved key.
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          htmlFor={`${formId}-name`}
          label="Name"
          hint="What you'll pick this model by, in plain language."
        >
          {(field) => (
            <Input
              {...field}
              placeholder="e.g. Fast drafts"
              value={form.name}
              onChange={(event) => onChange({ ...form, name: event.target.value })}
            />
          )}
        </Field>
        {/* Plain-children `Field`: the id belongs on `SelectTrigger`, not on the
            composite's root, so the function form has nothing to hand it. */}
        <Field htmlFor={`${formId}-provider`} label="Provider">
          <Select value={form.provider} onValueChange={(value) => onChange({ ...form, provider: value })}>
            <SelectTrigger id={`${formId}-provider`}>
              <SelectValue placeholder="Choose a provider" />
            </SelectTrigger>
            <SelectContent>
              {PROVIDERS.map((entry) => (
                <SelectItem key={entry.value} value={entry.value}>
                  {entry.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Field>
        <Field htmlFor={`${formId}-model`} label="Model">
          {(field) => (
            <Input
              {...field}
              placeholder={modelPlaceholder}
              value={form.model}
              onChange={(event) => onChange({ ...form, model: event.target.value })}
            />
          )}
        </Field>
        <Field
          htmlFor={`${formId}-modality`}
          label="What is this model for?"
          hint={MODALITY_HINT[form.modality as Modality] ?? ''}
        >
          <Select
            value={form.modality}
            onValueChange={(value) => onChange({ ...form, modality: value })}
          >
            <SelectTrigger id={`${formId}-modality`} aria-label="What is this model for?">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {MODALITIES.map((entry) => (
                <SelectItem key={entry} value={entry}>
                  {MODALITY_LABEL[entry]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Field>
        {provider?.needsKey ? (
          <Field htmlFor={`${formId}-key`} label="API key">
            {(field) => (
              <Input
                {...field}
                type="password"
                placeholder="Paste the provider's API key"
                value={form.apiKey}
                onChange={(event) => onChange({ ...form, apiKey: event.target.value })}
              />
            )}
          </Field>
        ) : isBedrock ? (
          <>
            <Field htmlFor={`${formId}-aws-key`} label="AWS access key ID (optional)">
              {(field) => (
                <Input
                  {...field}
                  placeholder="AKIA…"
                  value={form.awsAccessKeyId}
                  onChange={(event) => onChange({ ...form, awsAccessKeyId: event.target.value })}
                />
              )}
            </Field>
            <Field htmlFor={`${formId}-aws-secret`} label="AWS secret access key">
              {(field) => (
                <Input
                  {...field}
                  type="password"
                  placeholder="Paste the secret access key"
                  value={form.awsSecretAccessKey}
                  onChange={(event) => onChange({ ...form, awsSecretAccessKey: event.target.value })}
                />
              )}
            </Field>
            <Field htmlFor={`${formId}-aws-token`} label="AWS session token (optional)">
              {(field) => (
                <Input
                  {...field}
                  type="password"
                  placeholder="For temporary credentials"
                  value={form.awsSessionToken}
                  onChange={(event) => onChange({ ...form, awsSessionToken: event.target.value })}
                />
              )}
            </Field>
            <Field htmlFor={`${formId}-region`} label="AWS region (optional)">
              {(field) => (
                <Input
                  {...field}
                  placeholder="e.g. us-east-1"
                  value={form.region}
                  onChange={(event) => onChange({ ...form, region: event.target.value })}
                />
              )}
            </Field>
          </>
        ) : (
          // Keyless providers only: a keyed one authenticates with its bearer
          // key and LiteLLM knows its endpoint, and Bedrock derives its SigV4
          // endpoint from the region.
          //
          // P5.1 had briefly rendered this for keyed providers too, so a hosted
          // OpenAI-compatible embedding endpoint could take a key *and* an
          // address. That is main's call to make and main kept them exclusive
          // (CHG-G1), so this follows main. A gateway that needs both is still
          // reachable through the API, which sets no allowlist on `provider`.
          <Field htmlFor={`${formId}-url`} label="Server address (optional)">
            {(field) => (
              <Input
                {...field}
                placeholder="e.g. http://localhost:11434"
                value={form.baseUrl}
                onChange={(event) => onChange({ ...form, baseUrl: event.target.value })}
              />
            )}
          </Field>
        )}
      </div>
      {isBedrock && (
        <p className="mt-3 text-xs text-ink-3">
          Enter an access key to use this workspace’s own AWS credentials (stored encrypted).
          Leave it blank to fall back to the AI worker’s credentials (IAM role or <code>AWS_*</code>{' '}
          environment). Enable model access for the model in your Bedrock console first.
        </p>
      )}
      {error && <p className="mt-3 text-sm text-danger-ink">{error}</p>}
    </form>
  );
}
