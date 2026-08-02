import { describe, expect, it } from 'vitest';

import { PROVIDERS as FORM_PROVIDERS } from '../components/create/ModelProfileFields';
import { PROVIDERS, providerLabel } from './models';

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
  it('matches the model-profile form list, id for id and label for label', () => {
    // Two lists exist (this one for reading a stored value back as prose, the
    // form's for the Provider dropdown and its `needsKey` behaviour). Adding a
    // provider to one and not the other renders the raw id somewhere — this is
    // the assertion that catches the half-done edit.
    expect(PROVIDERS.map((entry) => [entry.value, entry.label])).toEqual(
      FORM_PROVIDERS.map((entry) => [entry.value, entry.label]),
    );
  });
});
