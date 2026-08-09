import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SkillImportDialog, importedSummary } from './SkillImportDialog';
import type { Skill } from '../../lib/skills';

const skill = (name: string): Skill => ({
  id: '01980000-0000-7000-8000-000000000001',
  name,
  description: '',
  content_md: `---\nname: ${name}\ndescription: x\n---\n\nbody`,
  version: 1,
  skill_version_id: '01980000-0000-7000-8000-0000000000a1',
  scan_status: 'pending',
  scan_findings: [],
  created_at: '2026-08-01T10:00:00Z',
  updated_at: '2026-08-01T10:00:00Z',
  attached_agents: 0,
  source: null,
});

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SkillImportDialog isOpen onClose={() => {}} />
    </QueryClientProvider>,
  );
}

/** Radix Tabs switches on mousedown, not click. */
function selectTab(name: string) {
  const tab = screen.getByRole('tab', { name });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

afterEach(() => vi.unstubAllGlobals());

describe('SkillImportDialog', () => {
  it('imports from a git URL with the branch and folder as source config', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        json({ created: ['humanizer'], updated: [], items: [skill('humanizer')] }, 201),
      );
    vi.stubGlobal('fetch', fetchMock);
    mount();

    fireEvent.change(screen.getByLabelText('Repository URL'), {
      target: { value: 'https://github.com/blader/humanizer' },
    });
    fireEvent.change(screen.getByLabelText('Branch or tag'), { target: { value: 'main' } });
    fireEvent.change(screen.getByLabelText('Folder'), { target: { value: 'skills' } });
    fireEvent.click(screen.getByRole('button', { name: 'Import from Git' }));

    await screen.findByText('Imported 1 skill — they’re being safety-checked now.');
    const [path, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(path).toBe('/api/skills/import-source');
    expect(JSON.parse(String(init.body))).toEqual({
      source: 'git',
      config: { url: 'https://github.com/blader/humanizer', ref: 'main', path: 'skills' },
    });
    expect(screen.getByText('New: humanizer')).toBeInTheDocument();
  });

  it('refuses a non-https URL before it ever reaches the server (SEC-C1, IS7)', () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    mount();

    fireEvent.change(screen.getByLabelText('Repository URL'), {
      target: { value: 'git@github.com:blader/humanizer.git' },
    });

    expect(screen.getByText('Only https:// repository URLs can be imported.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Import from Git' })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('surfaces the server’s plain-language git failure', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          json(
            { error: { code: 'skill_source_error', message: 'could not reach that repository' } },
            422,
          ),
        ),
    );
    mount();

    fireEvent.change(screen.getByLabelText('Repository URL'), {
      target: { value: 'https://github.com/nope/nope' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Import from Git' }));

    expect(await screen.findByText('could not reach that repository')).toBeInTheDocument();
  });

  it('uploads each file on its own row, so one bad file does not stop the rest', async () => {
    const fetchMock = vi.fn().mockImplementation((_path: string, init: RequestInit) => {
      const body = JSON.parse(String(init.body)) as { content_md: string; origin: string };
      if (body.content_md.startsWith('---')) return Promise.resolve(json(skill('good-skill'), 201));
      return Promise.resolve(
        json(
          {
            error: {
              code: 'validation_error',
              message: "SKILL.md must start with a '---' frontmatter block declaring 'name'",
            },
          },
          422,
        ),
      );
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();
    selectTab('Upload files');

    fireEvent.change(screen.getByLabelText('Markdown files'), {
      target: {
        files: [
          new File(['---\nname: good-skill\ndescription: x\n---\n\nbody'], 'good.md'),
          new File(['no frontmatter here'], 'bad.md'),
        ],
      },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Import 2 files' }));

    expect(await screen.findByText('Imported as “good-skill”')).toBeInTheDocument();
    expect(
      screen.getByText("SKILL.md must start with a '---' frontmatter block declaring 'name'"),
    ).toBeInTheDocument();
    expect(
      (JSON.parse(String((fetchMock.mock.calls[0] as [string, RequestInit])[1].body)) as {
        origin: string;
      }).origin,
    ).toBe('upload');
  });

  it('says so when a selection is trimmed to the upload limit', () => {
    // Keeping the first 20 of 30 in silence is the worst version of this: the
    // import reports success and ten files were never read.
    mount();
    selectTab('Upload files');

    fireEvent.change(screen.getByLabelText('Markdown files'), {
      target: {
        files: Array.from(
          { length: 23 },
          (_, index) => new File([`---\nname: s${index}\n---\n\nbody`], `s${index}.md`),
        ),
      },
    });

    expect(screen.getByText(/Only the first 20 of your 23 files/)).toBeInTheDocument();
    expect(screen.getByText(/Bring the other 3 over in a second batch/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Import 20 files' })).toBeInTheDocument();
  });

  it('gives same-named files from different folders distinct rows', async () => {
    // Picking `a/SKILL.md` and `b/SKILL.md` is the ordinary case for the
    // skill-per-directory layout, and `file` is only the basename — so keying
    // the rows on it collides. React tolerates a duplicate key on first paint
    // and complains, which is the observable worth pinning.
    const warn = vi.spyOn(console, 'error').mockImplementation(() => {});
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(skill('first'), 201))
      .mockResolvedValueOnce(json(skill('second'), 201));
    vi.stubGlobal('fetch', fetchMock);
    mount();
    selectTab('Upload files');

    fireEvent.change(screen.getByLabelText('Markdown files'), {
      target: {
        files: [
          new File(['---\nname: first\n---\n\nbody'], 'SKILL.md'),
          new File(['---\nname: second\n---\n\nbody'], 'SKILL.md'),
        ],
      },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Import 2 files' }));

    expect(await screen.findByText('Imported as “first”')).toBeInTheDocument();
    expect(screen.getByText('Imported as “second”')).toBeInTheDocument();
    expect(screen.getAllByText('SKILL.md')).toHaveLength(2);
    expect(warn.mock.calls.flat().join(' ')).not.toMatch(/same key|duplicate key/i);
    warn.mockRestore();
  });

  it('creates a pasted document with origin "paste" — never a forged git cue', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(skill('pasted-skill'), 201));
    vi.stubGlobal('fetch', fetchMock);
    mount();
    selectTab('Paste');

    fireEvent.change(screen.getByLabelText('SKILL.md'), {
      target: { value: '---\nname: pasted-skill\ndescription: x\n---\n\nbody' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Import skill' }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const body = JSON.parse(String((fetchMock.mock.calls[0] as [string, RequestInit])[1].body));
    expect(body.origin).toBe('paste');
    expect(await screen.findByText(/Imported 1 skill/)).toBeInTheDocument();
  });

  it('names the marketplace escape hatch without offering a registry tab (D-SK2)', () => {
    vi.stubGlobal('fetch', vi.fn());
    mount();
    expect(
      screen.getByText(/Marketplace pages usually point at a GitHub repository/),
    ).toBeInTheDocument();
    expect(screen.queryByRole('tab', { name: /marketplace/i })).toBeNull();
  });
});

describe('importedSummary', () => {
  it('counts created and updated together and pluralises', () => {
    expect(importedSummary({ created: ['a'], updated: [], items: [] })).toContain('1 skill —');
    expect(importedSummary({ created: ['a'], updated: ['b'], items: [] })).toContain('2 skills —');
  });
});
