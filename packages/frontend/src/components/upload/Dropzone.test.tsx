import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { Dropzone, acceptsFile, stageFiles, type StagedFile } from './Dropzone';

const file = (name: string, size = 10, type = '') => {
  const made = new File(['x'], name, { type });
  Object.defineProperty(made, 'size', { value: size });
  return made;
};

describe('acceptsFile', () => {
  it('takes anything when no filter is set', () => {
    expect(acceptsFile(file('notes.docx'), undefined)).toBe(true);
    expect(acceptsFile(file('notes.docx'), '')).toBe(true);
  });

  it('matches on extension, which is what the user actually chose', () => {
    // A browser's mime guess for `.md` is routinely '' or text/plain, so an
    // extension list has to work on its own or markdown becomes unuploadable.
    expect(acceptsFile(file('notes.md'), '.md,.txt')).toBe(true);
    expect(acceptsFile(file('notes.pdf'), '.md,.txt')).toBe(false);
  });

  it('matches on mime and on a wildcard family', () => {
    expect(acceptsFile(file('a.pdf', 10, 'application/pdf'), 'application/pdf')).toBe(true);
    expect(acceptsFile(file('a.png', 10, 'image/png'), 'image/*')).toBe(true);
    expect(acceptsFile(file('a.pdf', 10, 'application/pdf'), 'image/*')).toBe(false);
  });

  it('is case-insensitive on both sides', () => {
    expect(acceptsFile(file('REPORT.PDF'), '.pdf')).toBe(true);
  });
});

describe('stageFiles', () => {
  it('marks a rejected file rather than dropping it', () => {
    // Someone who drags twelve files and gets ten needs to know which two did
    // not make it, and why. Silence is the failure mode this avoids.
    const staged = stageFiles([file('ok.md'), file('no.exe')], { accept: '.md' });
    expect(staged.map((s) => s.status)).toEqual(['pending', 'error']);
    expect(staged[1].error).toMatch(/supported file type/);
  });

  it('marks a file over the cap, naming the cap', () => {
    const staged = stageFiles([file('huge.md', 5000)], { accept: '.md', maxBytes: 1000 });
    expect(staged[0].status).toBe('error');
    expect(staged[0].error).toContain('1000 B');
  });

  it('passes everything through when there are no rules', () => {
    expect(stageFiles([file('a'), file('b')], {}).map((s) => s.status)).toEqual([
      'pending',
      'pending',
    ]);
  });
});

describe('Dropzone', () => {
  const staged: StagedFile[] = [
    { file: file('done.md', 12), status: 'done' },
    { file: file('waiting.md', 2048), status: 'pending' },
    { file: file('bad.exe'), status: 'error', error: 'Not a supported file type' },
  ];

  it('shows every staged file and what became of it', () => {
    render(<Dropzone staged={staged} onAdd={vi.fn()} />);
    expect(screen.getByText('done.md')).toBeInTheDocument();
    expect(screen.getByText('Uploaded')).toBeInTheDocument();
    // A pending file shows its size, which is the fact worth having before you
    // press upload.
    expect(screen.getByText('2.0 KB')).toBeInTheDocument();
    expect(screen.getByText('Not a supported file type')).toBeInTheDocument();
  });

  it('stages what is dropped, through the same rules', () => {
    const onAdd = vi.fn();
    render(<Dropzone staged={[]} onAdd={onAdd} accept=".md" />);
    fireEvent.drop(screen.getByText(/Drag files here/), {
      dataTransfer: { files: [file('a.md'), file('b.exe')] },
    });
    expect(onAdd).toHaveBeenCalledWith([
      expect.objectContaining({ status: 'pending' }),
      expect.objectContaining({ status: 'error' }),
    ]);
  });

  it('stages what is chosen through the input', () => {
    const onAdd = vi.fn();
    render(<Dropzone staged={[]} onAdd={onAdd} label="Choose documents" />);
    fireEvent.change(screen.getByLabelText('Choose documents'), {
      target: { files: [file('a.md')] },
    });
    expect(onAdd).toHaveBeenCalledTimes(1);
  });

  it('says only what it actually accepts', () => {
    // P11.1: the copy this replaced advertised Word documents the pipeline has
    // no parser for. The hint is the caller's, so it can tell the truth.
    render(<Dropzone staged={[]} onAdd={vi.fn()} hint="PDF, Markdown, text, HTML or JSON." />);
    expect(screen.getByText('PDF, Markdown, text, HTML or JSON.')).toBeInTheDocument();
  });

  it('takes nothing while it is disabled', () => {
    const onAdd = vi.fn();
    render(<Dropzone staged={[]} onAdd={onAdd} disabled />);
    fireEvent.drop(screen.getByText(/Drag files here/), {
      dataTransfer: { files: [file('a.md')] },
    });
    expect(onAdd).not.toHaveBeenCalled();
  });
});
