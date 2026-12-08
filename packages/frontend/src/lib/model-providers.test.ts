import { describe, expect, it } from 'vitest';

import { PROVIDERS, providerFor, providerLabel } from './model-providers';

describe('providerLabel', () => {
  it('reads a provider id as prose', () => {
    expect(providerLabel('anthropic')).toBe('Anthropic');
    expect(providerLabel('openrouter')).toBe('OpenRouter');
  });

  it('falls back to the raw value for a provider it does not know', () => {
    // `provider` is free-text server-side, so the API can hold values this
    // list has never heard of — show them rather than an empty cell.
    expect(providerLabel('together')).toBe('together');
  });
});

describe('PROVIDERS', () => {
  it('offers each provider once, with a label and a key policy', () => {
    // One list feeds the Provider dropdown, the `needsKey` branch in the form,
    // and every place a stored provider is read back as prose. A half-filled
    // entry breaks one of those three silently.
    expect(new Set(PROVIDERS.map((entry) => entry.value)).size).toBe(PROVIDERS.length);
    for (const entry of PROVIDERS) {
      expect(entry.label.trim()).not.toBe('');
      expect(typeof entry.needsKey).toBe('boolean');
    }
  });

  it('treats the gateways as bearer-key providers', () => {
    // Bedrock is SigV4 and Ollama is a local server — neither takes an API key,
    // and the form's field branch is driven entirely by this flag.
    expect(providerFor('openrouter')?.needsKey).toBe(true);
    expect(providerFor('bedrock')?.needsKey).toBe(false);
    expect(providerFor('ollama')?.needsKey).toBe(false);
  });

  it('has no entry for a provider it does not offer', () => {
    expect(providerFor('together')).toBeUndefined();
  });
});
