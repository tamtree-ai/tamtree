import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ModelChip, providerMark } from './model-chip';

describe('providerMark', () => {
  it('maps every known provider to its own stable abbreviation and wash', () => {
    expect(providerMark('anthropic')).toEqual({
      abbr: 'AN',
      bg: 'bg-identity-0-soft',
      text: 'text-identity-0-ink',
    });
    expect(providerMark('openai')).toMatchObject({ abbr: 'OA' });
    expect(providerMark('google')).toMatchObject({ abbr: 'GO' });
    expect(providerMark('bedrock')).toMatchObject({ abbr: 'BR' });
    expect(providerMark('azure')).toMatchObject({ abbr: 'AZ' });
  });

  it('is case- and whitespace-insensitive', () => {
    expect(providerMark(' Anthropic ')).toMatchObject({ abbr: 'AN' });
  });

  it('falls back to a neutral wash with the first two letters for an unknown provider', () => {
    expect(providerMark('mistral')).toEqual({
      abbr: 'MI',
      bg: 'bg-neutral-soft',
      text: 'text-ink-2',
    });
  });

  it('handles a null/undefined provider without throwing', () => {
    expect(providerMark(null)).toEqual({ abbr: '—', bg: 'bg-neutral-soft', text: 'text-ink-2' });
    expect(providerMark(undefined)).toEqual({
      abbr: '—',
      bg: 'bg-neutral-soft',
      text: 'text-ink-2',
    });
  });
});

describe('ModelChip', () => {
  it('renders the provider badge aria-hidden, with the model name as the accessible text', () => {
    render(<ModelChip provider="anthropic" model="claude-sonnet-5" />);
    const badge = screen.getByText('AN');
    expect(badge).toHaveAttribute('aria-hidden', 'true');
    expect(screen.getByText('claude-sonnet-5')).toBeTruthy();
    // The model name itself carries no aria-hidden — it's what a screen
    // reader announces.
    expect(screen.getByText('claude-sonnet-5')).not.toHaveAttribute('aria-hidden');
  });

  it('falls back to plain "Workspace default" text with no badge when there is no model', () => {
    render(<ModelChip provider={null} model={null} />);
    expect(screen.getByText('Workspace default')).toBeTruthy();
    expect(screen.queryByText('AN')).toBeNull();
  });

  it('shows the unknown-provider wash for a provider not in the known set', () => {
    render(<ModelChip provider="mistral" model="mistral-large" />);
    expect(screen.getByText('MI')).toBeTruthy();
  });
});
