/**
 * The model providers the UI knows about — one list, because there used to be
 * two and they drifted. The stored `provider` is free-text server-side
 * (`min_length=1, max_length=100`, no allowlist), so this list is what the UI
 * *offers* and can read back as prose, never a constraint on what exists: a
 * profile created through the API can name a provider that isn't here, and
 * `providerLabel` shows the raw value rather than an empty cell.
 *
 * Adding a gateway is one entry — LiteLLM normalizes the wire protocol, so
 * `provider/model` is the whole configuration. Only add one when a customer
 * asks and the UX needs it (§5 decision record); every OpenAI-compatible
 * gateway is already reachable through the API today.
 */

export interface ModelProviderOption {
  /** The value stored on the profile and sent to LiteLLM as the prefix. */
  value: string;
  /** Plain-language name, for the dropdown and for reading a profile back. */
  label: string;
  /** Bearer-key providers show the API-key field. Bedrock (SigV4) and Ollama
   *  (local) authenticate differently — see `ModelProfileFields`. */
  needsKey: boolean;
}

export const PROVIDERS: readonly ModelProviderOption[] = [
  { value: 'anthropic', label: 'Anthropic', needsKey: true },
  { value: 'openai', label: 'OpenAI', needsKey: true },
  { value: 'openrouter', label: 'OpenRouter', needsKey: true },
  { value: 'bedrock', label: 'Bedrock (AWS)', needsKey: false },
  { value: 'ollama', label: 'Ollama (local)', needsKey: false },
  { value: 'fake', label: 'FakeModel (dev)', needsKey: false },
];

export const providerFor = (provider: string): ModelProviderOption | undefined =>
  PROVIDERS.find((entry) => entry.value === provider);

/** Provider id → plain-language label, for anywhere a stored provider needs to
 * read as prose (the Models table, the Trust page's judge-model indicator)
 * rather than as the raw stored value. */
export const providerLabel = (provider: string): string => providerFor(provider)?.label ?? provider;
