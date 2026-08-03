import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ModelProfile } from '../lib/models';
import { ModelsPage } from './ModelsPage';

const profile = (overrides: Partial<ModelProfile>): ModelProfile => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'FakeModel (dev)',
  provider: 'fake',
  model: 'fakemodel',
  params: {},
  is_default: true,
  has_credential: false,
  modality: 'chat',
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: ModelProfile[], probeDim: number | null = null) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/test')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ ok: true, message: 'connected', latency_ms: 42, dim: probeDim }),
          {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          },
        ),
      );
    }
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(profile({ id: 'new', name: 'Fast drafts' })), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (init?.method === 'PUT') {
      return Promise.resolve(
        new Response(JSON.stringify(profile({ id: 'edited' })), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/models']}>
        <ModelsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ModelsPage', () => {
  it('lists profiles with provider, key status, and default toggle', async () => {
    stubApi([
      profile({}),
      profile({
        id: '01980000-0000-7000-8000-000000000002',
        name: 'Sonnet',
        provider: 'anthropic',
        model: 'claude-sonnet-5',
        is_default: false,
        has_credential: true,
        modality: 'chat',
      }),
    ]);
    mount();

    expect(await screen.findByText('FakeModel (dev)', { selector: 'td' })).toBeTruthy();
    expect(screen.getByText('Sonnet')).toBeTruthy();
    expect(screen.getByText('Anthropic · claude-sonnet-5')).toBeTruthy();
    expect(screen.getByText('Key saved')).toBeTruthy();
    expect(screen.getByText('No key')).toBeTruthy();
    expect(screen.getByLabelText('Use Sonnet by default')).toBeTruthy();
  });

  it('shows the empty state before any model exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No models yet.')).toBeTruthy();
    expect(screen.getByText('Add your first model')).toBeTruthy();
  });

  it('tests a connection and shows the latency', async () => {
    stubApi([profile({})]);
    mount();
    fireEvent.click(await screen.findByText('Test connection'));
    expect(await screen.findByText('Connected (42 ms)')).toBeTruthy();
  });

  it('creates a profile from the add form', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add model'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Fast drafts' } });
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'claude-haiku-4-5' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-ant-secret' } });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model'); // form closes after the save resolves

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Fast drafts',
      provider: 'anthropic',
      modality: 'chat',
      model: 'claude-haiku-4-5',
      params: {},
      api_key: 'sk-ant-secret',
    });
  });

  it('creates a Bedrock profile with a region and no API key', async () => {
    // Radix Select drives itself with pointer capture + scrollIntoView, neither
    // of which jsdom implements — stub them so the dropdown can open.
    Element.prototype.hasPointerCapture = () => false;
    Element.prototype.releasePointerCapture = () => {};
    Element.prototype.scrollIntoView = () => {};

    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add model'));

    fireEvent.pointerDown(screen.getByLabelText('Provider'), { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByRole('option', { name: 'Bedrock (AWS)' }));

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Bedrock Claude' } });
    fireEvent.change(screen.getByLabelText('Model'), {
      target: { value: 'us.anthropic.claude-sonnet-4-5-20250929-v1:0' },
    });
    fireEvent.change(screen.getByLabelText('AWS region (optional)'), {
      target: { value: 'us-east-1' },
    });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model'); // form closes after the save resolves

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Bedrock Claude',
      provider: 'bedrock',
      modality: 'chat',
      model: 'us.anthropic.claude-sonnet-4-5-20250929-v1:0',
      params: { aws_region_name: 'us-east-1' },
    });
  });

  it('labels an OpenRouter profile in the table, not the raw provider id', async () => {
    // The table reads the stored id back through `providerLabel`; without an
    // entry for it this cell shows the raw `openrouter`.
    stubApi([
      profile({
        id: 'or1',
        name: 'Router',
        provider: 'openrouter',
        model: 'anthropic/claude-sonnet-4.5',
        has_credential: true,
      }),
    ]);
    mount();
    expect(await screen.findByText('OpenRouter · anthropic/claude-sonnet-4.5')).toBeTruthy();
  });

  it('creates an OpenRouter profile with a key and a vendor/model id', async () => {
    Element.prototype.hasPointerCapture = () => false;
    Element.prototype.releasePointerCapture = () => {};
    Element.prototype.scrollIntoView = () => {};

    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add model'));

    fireEvent.pointerDown(screen.getByLabelText('Provider'), { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByRole('option', { name: 'OpenRouter' }));

    // A keyed gateway: API key, and nothing baked in as an endpoint — LiteLLM
    // knows OpenRouter's.
    //
    // ⚠️ Merge note (knowledge-rag P5.1 × CHG-G1): this used to assert the
    // Server address input was *absent*. P5.1 made it available to keyed
    // providers too, because a key and a custom endpoint are not alternatives —
    // an OpenAI-compatible gateway or a hosted embedding endpoint needs both,
    // and the exclusive form made those unreachable from the UI. What CHG-G1
    // actually cares about is that nothing is baked in, which is the blank
    // field here and the absent `base_url` in the POST below.
    expect(screen.getByLabelText('API key')).toBeTruthy();
    expect((screen.getByLabelText('Server address (optional)') as HTMLInputElement).value).toBe(
      '',
    );
    expect((screen.getByLabelText('Model') as HTMLInputElement).placeholder).toContain(
      'anthropic/claude-sonnet-4.5',
    );

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Router' } });
    fireEvent.change(screen.getByLabelText('Model'), {
      target: { value: 'anthropic/claude-sonnet-4.5' },
    });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-or-secret' } });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model'); // form closes after the save resolves

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Router',
      provider: 'openrouter',
      // P5.1 (migration 0076): every profile says what it is *for*, so a
      // create posts it. Main's OpenRouter tests predate the field.
      modality: 'chat',
      model: 'anthropic/claude-sonnet-4.5',
      params: {},
      api_key: 'sk-or-secret',
    });
    // No baked-in endpoint: LiteLLM's default `https://openrouter.ai/api/v1`.
    expect(body.params.base_url).toBeUndefined();
  });

  it('edits an OpenRouter profile, keeping the saved key and posting no base_url', async () => {
    const fetchMock = stubApi([
      profile({
        id: 'or1',
        name: 'Router',
        provider: 'openrouter',
        model: 'anthropic/claude-sonnet-4.5',
        has_credential: true,
      }),
    ]);
    mount();

    fireEvent.click(await screen.findByText('Edit'));
    // The roundtrip matches on `provider`, so a keyed gateway reopens keyed —
    // with its endpoint field blank, since the saved profile set none. See the
    // merge note on the create test above.
    expect(screen.getByLabelText('API key')).toBeTruthy();
    expect((screen.getByLabelText('Server address (optional)') as HTMLInputElement).value).toBe(
      '',
    );
    fireEvent.change(screen.getByLabelText('Model'), {
      target: { value: 'openai/gpt-5' },
    });
    fireEvent.click(screen.getByText('Save changes'));
    await screen.findByText('Add model');

    const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PUT');
    const body = JSON.parse(String((put![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Router',
      provider: 'openrouter',
      // P5.1 (migration 0076): every profile says what it is *for*, so a
      // create posts it. Main's OpenRouter tests predate the field.
      modality: 'chat',
      model: 'openai/gpt-5',
      params: {},
    });
    expect(body.api_key).toBeUndefined(); // blank key field → stored key kept
  });

  it('edits a profile through the row Edit action, keeping the saved key', async () => {
    const fetchMock = stubApi([
      profile({
        id: 'p1',
        name: 'Bedrock Haiku',
        provider: 'bedrock',
        model: 'us.anthropic.claude-haiku-4-5',
        params: { aws_region_name: 'us-east-1' },
        has_credential: true,
        modality: 'chat',
      }),
    ]);
    mount();

    fireEvent.click(await screen.findByText('Edit'));
    const modelInput = screen.getByLabelText('Model') as HTMLInputElement;
    expect(modelInput.value).toBe('us.anthropic.claude-haiku-4-5');
    fireEvent.change(modelInput, {
      target: { value: 'us.anthropic.claude-haiku-4-5-20251001-v1:0' },
    });
    fireEvent.click(screen.getByText('Save changes'));
    await screen.findByText('Add model'); // form closes after the save resolves

    const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PUT');
    expect(put).toBeTruthy();
    expect(String(put![0])).toContain('/api/models/p1');
    const body = JSON.parse(String((put![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Bedrock Haiku',
      provider: 'bedrock',
      modality: 'chat',
      model: 'us.anthropic.claude-haiku-4-5-20251001-v1:0',
      params: { aws_region_name: 'us-east-1' },
    });
    // Credential fields left blank → not sent, so the stored key is kept.
    expect(body.api_key).toBeUndefined();
    expect(body.aws_credential).toBeUndefined();
  });

  it('sends per-workspace AWS keys as aws_credential, params region-only', async () => {
    Element.prototype.hasPointerCapture = () => false;
    Element.prototype.releasePointerCapture = () => {};
    Element.prototype.scrollIntoView = () => {};

    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add model'));

    fireEvent.pointerDown(screen.getByLabelText('Provider'), { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByRole('option', { name: 'Bedrock (AWS)' }));

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Bedrock BYO' } });
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'anthropic.claude' } });
    fireEvent.change(screen.getByLabelText('AWS access key ID (optional)'), {
      target: { value: 'AKIATEST' },
    });
    fireEvent.change(screen.getByLabelText('AWS secret access key'), {
      target: { value: 'shhh-secret' },
    });
    fireEvent.change(screen.getByLabelText('AWS region (optional)'), {
      target: { value: 'us-east-1' },
    });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model');

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Bedrock BYO',
      provider: 'bedrock',
      modality: 'chat',
      model: 'anthropic.claude',
      params: { aws_region_name: 'us-east-1' },
      aws_credential: {
        aws_access_key_id: 'AKIATEST',
        aws_secret_access_key: 'shhh-secret',
        aws_region_name: 'us-east-1',
      },
    });
    expect(body.api_key).toBeUndefined();
  });

  // -- P5.1: what a model is for ------------------------------------------------

  it('shows what each model is for', async () => {
    stubApi([profile({ modality: 'embedding' })]);
    mount();
    expect(await screen.findByText('Embeddings')).toBeTruthy();
  });

  it('reports the vector width an embedding probe found', async () => {
    // The width is the whole reason the embedding probe is worth running: a
    // profile swap that changes it is what the P3.4 drift guard refuses.
    stubApi([profile({ modality: 'embedding' })], 768);
    mount();
    fireEvent.click(await screen.findByText('Test connection'));
    expect(await screen.findByText(/768 dimensions/)).toBeTruthy();
  });

  it('creates an embedding profile with both a key and a server address', async () => {
    // CHG-G1: a key and a custom endpoint are not alternatives — an
    // OpenAI-compatible embedding gateway needs both, and making them exclusive
    // is what made those unreachable from the UI.
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(screen.getByText('Add model'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Embeds' } });
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'text-embed-3' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-test' } });
    fireEvent.change(screen.getByLabelText('Server address (optional)'), {
      target: { value: 'https://gateway.example.com/v1' },
    });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model');

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body.api_key).toBe('sk-test');
    expect(body.params).toEqual({ base_url: 'https://gateway.example.com/v1' });
  });
});
