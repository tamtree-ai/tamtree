import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TemplateOriginChip } from './TemplateOriginChip';

function stubOrigin(response: () => Response) {
  const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(response()));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

afterEach(() => vi.unstubAllGlobals());

function renderChip(kind = 'Agent', resourceId = 'agent-1') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <TemplateOriginChip kind={kind} resourceId={resourceId} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('TemplateOriginChip', () => {
  it('renders the package name and version once the origin resolves', async () => {
    const fetchMock = stubOrigin(() =>
      json({
        install_id: 'install-1',
        package_name: 'support-crew',
        package_version: '1.2.0',
        slug: 'support-crew',
        imported_at: '2026-08-01T00:00:00Z',
      }),
    );
    renderChip('Agent', 'agent-1');

    expect(await screen.findByText(/From template · support-crew v1.2.0/)).toBeTruthy();
    expect(screen.getByRole('link')).toHaveProperty('pathname', '/templates');
    // A wrong `kind`/`resourceId` at a call site would still render green
    // here unless the URL itself is checked — the 404 case is silent by
    // design, so nothing else would catch it.
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/templates/origin/Agent/agent-1',
      expect.anything(),
    );
  });

  it('renders nothing when the resource has no recorded origin (404)', async () => {
    const fetchMock = stubOrigin(() => json({ error: { code: 'not_found', message: 'no origin' } }, 404));
    const { container } = renderChip('KnowledgeBase', 'kb-1');

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/templates/origin/KnowledgeBase/kb-1',
      expect.anything(),
    );
    await waitFor(() => expect(container.textContent).toBe(''));
    expect(screen.queryByRole('link')).toBeNull();
  });
});
