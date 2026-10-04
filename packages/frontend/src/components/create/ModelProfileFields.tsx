/**
 * The model-profile form's fields — shared by `/models/new`, `/models/:id` and
 * `NewModelProfileDrawer`, so the three cannot drift. The drawer only ever
 * uses the create path (a drawer has no notion of "editing" a profile you
 * didn't open from), which is what `editingName` marks.
 *
 * Every row is a `Field`: it owns the label, the hint and the wiring between
 * them, which a bare `Label` + control pair left to each caller to remember.
 */

import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import {
  Field,
  Input,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "../ui";
import { cn } from "../../lib/utils";
import { listModelCollections } from "../../lib/model-collections";
import { PROVIDERS, providerFor } from "../../lib/model-providers";
import {
  MODALITIES,
  MODALITY_HINT,
  MODALITY_LABEL,
  type ModelProfile,
  type ModelProfileCreate,
  type Modality,
} from "../../lib/models";

/** Per-provider hint for the free-text Model field — the id format differs
 * enough between providers that one generic example misleads. OpenRouter is
 * the one users reliably get wrong: it wants the `vendor/model` id, not the
 * bare model name. */
const MODEL_PLACEHOLDERS: Record<string, string> = {
  bedrock: "e.g. us.anthropic.claude-sonnet-4-5-20250929-v1:0",
  openrouter:
    "e.g. anthropic/claude-sonnet-4.5 — vendor/model, from openrouter.ai/models",
};
const DEFAULT_MODEL_PLACEHOLDER = "e.g. claude-sonnet-5";

export const EMPTY_MODEL_PROFILE_FORM = {
  name: "",
  provider: "anthropic",
  modality: "chat",
  model: "",
  apiKey: "",
  baseUrl: "",
  region: "",
  awsAccessKeyId: "",
  awsSecretAccessKey: "",
  awsSessionToken: "",
  /** Which collections this model is in. A flat set — the model form answers
   *  "which collections", the collection's own page answers "in what order". */
  collectionIds: [] as string[],
};

export type ModelProfileFormState = typeof EMPTY_MODEL_PROFILE_FORM;

/**
 * A Bedrock profile needs the workspace's own AWS key pair — there is no
 * fallback to the AI worker's AWS identity. On an edit, `hasStoredKey` means the
 * pair is already saved and blank fields keep it.
 */
export function modelProfileFormCanSave(
  form: ModelProfileFormState,
  { hasStoredKey = false }: { hasStoredKey?: boolean } = {},
): boolean {
  if (form.name.trim() === "" || form.model.trim() === "") return false;
  if (form.provider !== "bedrock") return true;
  const keyId = form.awsAccessKeyId.trim() !== "";
  const secret = form.awsSecretAccessKey.trim() !== "";
  return keyId === secret && (keyId || hasStoredKey);
}

/**
 * Build the request body shared by create and update. A Bedrock profile
 * brings the workspace's own SigV4 creds (stored encrypted) — never the
 * worker's AWS credential chain. Region is the
 * only param that ever rides in plaintext `params` — the secrets go in
 * `aws_credential`. On an update, blank credential fields simply aren't
 * sent, so the stored key is kept.
 */
export function composeModelProfileBody(
  form: ModelProfileFormState,
  /**
   * Whether this form manages collection membership.
   *
   * Defaults to **false**, and that default is the point: on an update the
   * server reads an absent `collection_ids` as "leave membership alone" and a
   * present one as the complete set — so a form that cannot edit collections
   * sending its empty default would silently drop the profile out of every
   * collection it is in. Only the two surfaces that render the picker say true.
   */
  { collections = false }: { collections?: boolean } = {},
): ModelProfileCreate {
  const isBedrock = form.provider === "bedrock";
  const awsCredential =
    isBedrock && form.awsAccessKeyId.trim()
      ? {
          aws_access_key_id: form.awsAccessKeyId.trim(),
          aws_secret_access_key: form.awsSecretAccessKey.trim(),
          ...(form.awsSessionToken.trim()
            ? { aws_session_token: form.awsSessionToken.trim() }
            : {}),
          ...(form.region.trim()
            ? { aws_region_name: form.region.trim() }
            : {}),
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
    ...(collections ? { collection_ids: form.collectionIds } : {}),
    ...(awsCredential
      ? { aws_credential: awsCredential }
      : form.apiKey.trim()
        ? { api_key: form.apiKey.trim() }
        : {}),
  };
}

/** Prefill the form from an existing profile. Credential fields stay blank —
 * the stored key is kept unless the user retypes one. */
export function modelProfileFormFromProfile(
  profile: ModelProfile,
): ModelProfileFormState {
  const params = profile.params ?? {};
  return {
    name: profile.name,
    provider: profile.provider,
    modality: profile.modality || "chat",
    model: profile.model,
    apiKey: "",
    baseUrl: typeof params.base_url === "string" ? params.base_url : "",
    region:
      typeof params.aws_region_name === "string" ? params.aws_region_name : "",
    awsAccessKeyId: "",
    awsSecretAccessKey: "",
    awsSessionToken: "",
    collectionIds: profile.collection_ids ?? [],
  };
}

/**
 * Which collections this model belongs to, as toggles.
 *
 * **Membership here; order on the collection's page.** A scoped reversal of
 * "one editable home per control": membership is a flat set, and asking "which
 * collections is this model in" from the model is the natural question — but
 * *position* decides which model a collection tries first (D2), and a form that
 * could set it from two places would let saving a model silently re-point every
 * agent routing through that collection. So joining always appends to the tail,
 * and the hint says where the order lives.
 *
 * Filtered to the form's modality, because the server refuses the mismatch
 * (422 `modality_mismatch`) — offering a collection that cannot accept this
 * model would be an option whose only outcome is an error.
 */
function CollectionChips({
  formId,
  modality,
  selected,
  onToggle,
}: {
  formId: string;
  modality: string;
  selected: string[];
  onToggle: (id: string) => void;
}) {
  const collections = useQuery({
    queryKey: ["model-collections"],
    queryFn: listModelCollections,
  });
  const eligible = (collections.data?.items ?? []).filter(
    (collection) => collection.modality === modality,
  );

  return (
    <Field
      htmlFor={`${formId}-collections`}
      label="Collections"
      className="sm:col-span-2"
      hint="Order — and which model a collection tries first — is set on the collection."
    >
      {eligible.length === 0 ? (
        <p className="text-sm text-ink-3">
          {collections.isLoading ? (
            "Loading…"
          ) : (
            <>
              No collections take{" "}
              {MODALITY_LABEL[modality as Modality] ?? modality} models yet.{" "}
              <Link
                to="/model-collections"
                className="font-semibold text-brand hover:underline"
              >
                Make one →
              </Link>
            </>
          )}
        </p>
      ) : (
        <div
          id={`${formId}-collections`}
          role="group"
          aria-label="Collections"
          className="flex flex-wrap gap-1.5"
        >
          {eligible.map((collection) => {
            const on = selected.includes(collection.id);
            return (
              <button
                key={collection.id}
                type="button"
                aria-pressed={on}
                onClick={() => onToggle(collection.id)}
                className={cn(
                  "rounded-full border px-3 py-1 text-sm transition-[border-color,background-color]",
                  "focus-visible:outline-none focus-visible:shadow-[0_0_0_3px_var(--brand-ring)]",
                  on
                    ? "border-brand bg-brand-soft font-semibold text-brand-ink"
                    : "border-line-2 bg-surface text-ink-2 hover:border-line-strong hover:bg-nested",
                )}
              >
                {collection.name}
              </button>
            );
          })}
        </div>
      )}
    </Field>
  );
}

export function ModelProfileFields({
  formId,
  form,
  onChange,
  onSubmit,
  error,
  editingName,
  showCollections = false,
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
  /** Off in the ≤3-field create drawer, which is deliberately the shortest path
   *  to a working model — it tells you afterwards that the model is in no
   *  collection, rather than asking a question you have no context for yet. */
  showCollections?: boolean;
}) {
  const provider = providerFor(form.provider);
  const isBedrock = form.provider === "bedrock";
  const modelPlaceholder =
    MODEL_PLACEHOLDERS[form.provider] ?? DEFAULT_MODEL_PLACEHOLDER;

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
          Editing <span className="font-medium text-ink">{editingName}</span>.
          Leave the credential fields blank to keep the saved key.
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
              onChange={(event) =>
                onChange({ ...form, name: event.target.value })
              }
            />
          )}
        </Field>
        {/* Plain-children `Field`: the id belongs on `SelectTrigger`, not on the
            composite's root, so the function form has nothing to hand it. */}
        <Field htmlFor={`${formId}-provider`} label="Provider">
          <Select
            value={form.provider}
            onValueChange={(value) => onChange({ ...form, provider: value })}
          >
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
              onChange={(event) =>
                onChange({ ...form, model: event.target.value })
              }
            />
          )}
        </Field>
        <Field
          htmlFor={`${formId}-modality`}
          label="What is this model for?"
          hint={MODALITY_HINT[form.modality as Modality] ?? ""}
        >
          <Select
            value={form.modality}
            onValueChange={(value) => onChange({ ...form, modality: value })}
          >
            <SelectTrigger
              id={`${formId}-modality`}
              aria-label="What is this model for?"
            >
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
        {showCollections && (
          <CollectionChips
            formId={formId}
            modality={form.modality}
            selected={form.collectionIds}
            onToggle={(id) =>
              onChange({
                ...form,
                collectionIds: form.collectionIds.includes(id)
                  ? form.collectionIds.filter((entry) => entry !== id)
                  : [...form.collectionIds, id],
              })
            }
          />
        )}
        {provider?.needsKey ? (
          <Field htmlFor={`${formId}-key`} label="API key">
            {(field) => (
              <Input
                {...field}
                type="password"
                placeholder="Paste the provider's API key"
                value={form.apiKey}
                onChange={(event) =>
                  onChange({ ...form, apiKey: event.target.value })
                }
              />
            )}
          </Field>
        ) : isBedrock ? (
          <>
            <Field htmlFor={`${formId}-aws-key`} label="AWS access key ID">
              {(field) => (
                <Input
                  {...field}
                  placeholder="AKIA…"
                  value={form.awsAccessKeyId}
                  onChange={(event) =>
                    onChange({ ...form, awsAccessKeyId: event.target.value })
                  }
                />
              )}
            </Field>
            <Field
              htmlFor={`${formId}-aws-secret`}
              label="AWS secret access key"
            >
              {(field) => (
                <Input
                  {...field}
                  type="password"
                  placeholder="Paste the secret access key"
                  value={form.awsSecretAccessKey}
                  onChange={(event) =>
                    onChange({
                      ...form,
                      awsSecretAccessKey: event.target.value,
                    })
                  }
                />
              )}
            </Field>
            <Field
              htmlFor={`${formId}-aws-token`}
              label="AWS session token (optional)"
            >
              {(field) => (
                <Input
                  {...field}
                  type="password"
                  placeholder="For temporary credentials"
                  value={form.awsSessionToken}
                  onChange={(event) =>
                    onChange({ ...form, awsSessionToken: event.target.value })
                  }
                />
              )}
            </Field>
            <Field htmlFor={`${formId}-region`} label="AWS region (optional)">
              {(field) => (
                <Input
                  {...field}
                  placeholder="us-east-1 if left blank"
                  value={form.region}
                  onChange={(event) =>
                    onChange({ ...form, region: event.target.value })
                  }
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
                onChange={(event) =>
                  onChange({ ...form, baseUrl: event.target.value })
                }
              />
            )}
          </Field>
        )}
      </div>
      {isBedrock && (
        <p className="mt-3 text-xs text-ink-3">
          Bedrock runs on your own AWS account: enter an access key from an IAM
          user that may call <code>bedrock:InvokeModel</code> (stored
          encrypted). Enable model access for the model in your Bedrock console
          first.
        </p>
      )}
      {error && <p className="mt-3 text-sm text-danger-ink">{error}</p>}
    </form>
  );
}
