import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { beforeAll, describe, expect, it, vi } from 'vitest';

// Radix Select scrolls the highlighted item into view on open; jsdom has no
// layout, so stub it (standard Radix-in-jsdom shim).
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
});

/** Open the closed select via keyboard — pointer events need real layout.
 *  The trigger is disabled until the profile query resolves, so wait for it. */
async function openMenu() {
  const trigger = await screen.findByRole('combobox', { name: 'Model' });
  await waitFor(() => expect(trigger).toBeEnabled());
  fireEvent.keyDown(trigger, { key: 'ArrowDown' });
  return trigger;
}

import type { ModelProfile } from '../lib/models';
import type { RoutingRule } from '../lib/routing';
import { applySelection, ModelPickerControl } from './ModelPickerControl';

const profile = (name: string, overrides: Partial<ModelProfile> = {}): ModelProfile => ({
  id: `id-${name}`,
  name,
  provider: 'openai',
  model: 'gpt-4o-mini',
  params: {},
  is_default: false,
  has_credential: true,
  modality: 'chat',
  created_at: '2026-07-14T10:00:00',
  updated_at: '2026-07-14T10:00:00',
  ...overrides,
});

const PROFILES: ModelProfile[] = [
  profile('workspace-default', { is_default: true, model: 'gpt-4o-mini' }),
  profile('gpt-4o', { model: 'gpt-4o' }),
  profile('claude-sonnet', { provider: 'anthropic', model: 'claude-sonnet-5' }),
];

const RULES: RoutingRule[] = [
  { tier: 'fast', profile_names: ['workspace-default'], updated_at: '2026-07-14T10:00:00' },
];

interface SetupOptions {
  profileValue?: unknown;
  tierValue?: unknown;
  hasTier?: boolean;
  profiles?: ModelProfile[];
  rules?: RoutingRule[];
  failProfiles?: boolean;
}

function setup(options: SetupOptions = {}) {
  const onChange = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/api/models')) {
        if (options.failProfiles) return json({ error: 'boom' }, 500);
        return json({ items: options.profiles ?? PROFILES });
      }
      if (url.endsWith('/api/routing-rules')) return json({ items: options.rules ?? RULES });
      return json({ items: [] });
    }),
  );
  const result = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ModelPickerControl
          profileValue={options.profileValue ?? ''}
          tierValue={options.tierValue ?? ''}
          hasTier={options.hasTier ?? true}
          onChange={onChange}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...result, onChange };
}

describe('ModelPickerControl rendering', () => {
  it('shows Workspace default when both params are blank', async () => {
    setup();
    const trigger = await screen.findByRole('combobox', { name: 'Model' });
    expect(trigger).toHaveTextContent('Workspace default');
  });

  it('shows the tier label when only model_tier is set', async () => {
    setup({ tierValue: 'fast' });
    const trigger = await screen.findByRole('combobox', { name: 'Model' });
    expect(trigger).toHaveTextContent('Fast');
  });

  it('shows the profile name when model_profile pins a known profile', async () => {
    setup({ profileValue: 'gpt-4o' });
    const trigger = await screen.findByRole('combobox', { name: 'Model' });
    expect(trigger).toHaveTextContent('gpt-4o');
  });

  it('renders an unknown stored profile as a warning, value intact', async () => {
    setup({ profileValue: 'deleted-profile' });
    const trigger = await screen.findByRole('combobox', { name: 'Model' });
    expect(trigger).toHaveTextContent('deleted-profile');
    expect(
      await screen.findByText(/unknown model profile — pick another/i),
    ).toBeInTheDocument();
  });

  it('omits the Smart-routing group when the node has no tier param (Embed)', async () => {
    setup({ hasTier: false });
    await openMenu();
    expect(await screen.findByText('Your models')).toBeInTheDocument();
    expect(screen.queryByText('Smart routing')).not.toBeInTheDocument();
  });

  it('groups tiers and profiles when the node has both params', async () => {
    setup();
    await openMenu();
    expect(await screen.findByText('Smart routing')).toBeInTheDocument();
    expect(screen.getByText('Your models')).toBeInTheDocument();
    for (const name of ['Fast', 'Balanced', 'Deep', 'gpt-4o', 'claude-sonnet']) {
      expect(screen.getByText(name)).toBeInTheDocument();
    }
  });

  it('renders an {{ }} value as a raw expression input and edits model_profile', async () => {
    const { onChange } = setup({ profileValue: '{{ $json["m"] }}' });
    const input = await screen.findByRole('textbox', { name: 'Model expression' });
    expect(input).toHaveValue('{{ $json["m"] }}');
    fireEvent.change(input, { target: { value: '{{ $json["model"] }}' } });
    expect(onChange).toHaveBeenCalledWith('model_profile', '{{ $json["model"] }}');
  });

  it('leaving the expression mode clears both params', async () => {
    const { onChange } = setup({ profileValue: '{{ $json["m"] }}' });
    fireEvent.click(await screen.findByRole('button', { name: /choose from the list/i }));
    expect(onChange).toHaveBeenCalledWith('model_profile', '');
    expect(onChange).toHaveBeenCalledWith('model_tier', '');
  });

  it('falls back to a plain text input when the profile fetch fails', async () => {
    const { onChange } = setup({ failProfiles: true, profileValue: 'gpt-4o' });
    const input = await screen.findByRole('textbox', { name: 'Model' });
    expect(input).toHaveValue('gpt-4o');
    fireEvent.change(input, { target: { value: 'other' } });
    expect(onChange).toHaveBeenCalledWith('model_profile', 'other');
  });

  it('links to the Models page when no profiles exist', async () => {
    setup({ profiles: [] });
    const link = await screen.findByRole('link', { name: /add a model profile/i });
    expect(link).toHaveAttribute('href', '/models');
  });

  it('annotates an unconfigured tier with the default fallback', async () => {
    setup(); // RULES configures only `fast`
    await openMenu();
    expect(
      (await screen.findAllByText(/no rule — uses the workspace default/i)).length,
    ).toBe(2); // balanced + deep
  });
});

describe('applySelection write contract (invariant I4)', () => {
  it('a tier writes model_tier and clears model_profile', () => {
    const onChange = vi.fn();
    expect(applySelection('tier:fast', true, onChange)).toBe(false);
    expect(onChange).toHaveBeenCalledWith('model_tier', 'fast');
    expect(onChange).toHaveBeenCalledWith('model_profile', '');
    expect(onChange).toHaveBeenCalledTimes(2);
  });

  it('a profile pins model_profile and clears model_tier', () => {
    const onChange = vi.fn();
    expect(applySelection('profile:gpt-4o', true, onChange)).toBe(false);
    expect(onChange).toHaveBeenCalledWith('model_profile', 'gpt-4o');
    expect(onChange).toHaveBeenCalledWith('model_tier', '');
    expect(onChange).toHaveBeenCalledTimes(2);
  });

  it('Workspace default clears both', () => {
    const onChange = vi.fn();
    expect(applySelection('default', true, onChange)).toBe(false);
    expect(onChange).toHaveBeenCalledWith('model_profile', '');
    expect(onChange).toHaveBeenCalledWith('model_tier', '');
  });

  it('never touches model_tier when the manifest has no tier param', () => {
    const onChange = vi.fn();
    applySelection('profile:gpt-4o', false, onChange);
    applySelection('default', false, onChange);
    expect(onChange.mock.calls.every(([name]) => name === 'model_profile')).toBe(true);
  });

  it('the fx escape clears the tier and reports fx mode', () => {
    const onChange = vi.fn();
    expect(applySelection('fx', true, onChange)).toBe(true);
    expect(onChange).toHaveBeenCalledWith('model_tier', '');
    expect(onChange).toHaveBeenCalledTimes(1); // model_profile kept until the user types
  });
});
