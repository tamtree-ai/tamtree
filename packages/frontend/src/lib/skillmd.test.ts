/**
 * The parser mirrors `tamtree_ai/skillmd.py` (cases shared with
 * `packages/ai/tests/test_skillmd.py` where they overlap), and IS8 — the
 * editor round-trip law — is pinned over a corpus of documents that
 * `compose(parse(x))` would *not* reproduce, which is exactly why the law is
 * stated over `skillContentToSave` instead.
 */

import { describe, expect, it } from 'vitest';

import {
  composeSkillMarkdown,
  NAME_MAX_LENGTH,
  parseSkillMarkdown,
  skillContentToSave,
  skillDraftDirty,
  SkillMarkdownError,
  skillScaffold,
} from './skillmd';

/** Shapes real SKILL.md files take, including the ones that made IS8 worth
 *  writing down: a humanizer-style document with extra frontmatter keys, HTML
 *  inside markdown, nested fences, odd spacing, CRLF endings. */
const CORPUS: Record<string, string> = {
  minimal: '---\nname: tiny\ndescription: Does one thing.\n---\n\nDo the thing.\n',
  humanizerShaped: [
    '---',
    'name: humanizer',
    'description: Rewrite AI-sounding prose so it reads like a person wrote it.',
    'version: 2.8.2',
    'license: MIT',
    '---',
    '',
    '# Humanizer',
    '',
    '## When to use',
    '',
    '- The draft reads like a press release',
    '- Someone asks for "less AI-sounding"',
    '',
    '## Rules',
    '',
    '1. Cut hedging',
    '2. Vary sentence length',
    '',
  ].join('\n'),
  htmlInMarkdown: [
    '---',
    'name: tag-rules',
    'description: How to handle tags in output.',
    '---',
    '',
    'Never output <script> tags.',
    '',
    'Wrap answers in <answer>…</answer>.',
    '',
    '<details><summary>More</summary>Inline HTML stays.</details>',
  ].join('\n'),
  nestedFences: [
    '---',
    'name: fences',
    'description: Shows a code block containing a code block.',
    '---',
    '',
    '````markdown',
    '```python',
    'print("hi")',
    '```',
    '````',
  ].join('\n'),
  oddSpacing: '---\nname:    spaced   \ndescription:   Lots   of   spaces.  \n---\n\n\n\nBody after blank lines.\n\n\n',
  quotedValues: `---\nname: "quoted-name"\ndescription: 'Single quoted.'\n---\n\nBody.\n`,
  commentedFrontmatter: [
    '---',
    '# this comment is dropped by both parsers',
    'name: commented',
    'description: Has a comment above it.',
    '---',
    '',
    'Body.',
  ].join('\n'),
  crlf: '---\r\nname: crlf\r\ndescription: Windows line endings.\r\n---\r\n\r\nBody line one.\r\nBody line two.\r\n',
  noBody: '---\nname: headers-only\ndescription: No body at all.\n---\n',
};

describe('parseSkillMarkdown', () => {
  it('reads name, description and body', () => {
    const parsed = parseSkillMarkdown(CORPUS.minimal);
    expect(parsed).toEqual({ name: 'tiny', description: 'Does one thing.', body: 'Do the thing.' });
  });

  it('ignores unknown frontmatter keys and comment lines', () => {
    expect(parseSkillMarkdown(CORPUS.humanizerShaped).name).toBe('humanizer');
    expect(parseSkillMarkdown(CORPUS.commentedFrontmatter).description).toBe(
      'Has a comment above it.',
    );
  });

  it('strips one matching pair of quotes, exactly like the server', () => {
    const parsed = parseSkillMarkdown(CORPUS.quotedValues);
    expect(parsed.name).toBe('quoted-name');
    expect(parsed.description).toBe('Single quoted.');
  });

  it('strips the body and trims frontmatter values', () => {
    const parsed = parseSkillMarkdown(CORPUS.oddSpacing);
    expect(parsed.name).toBe('spaced');
    expect(parsed.body).toBe('Body after blank lines.');
  });

  it('handles CRLF the way splitlines does', () => {
    expect(parseSkillMarkdown(CORPUS.crlf).body).toBe('Body line one.\nBody line two.');
  });

  it('accepts a document with no body', () => {
    expect(parseSkillMarkdown(CORPUS.noBody).body).toBe('');
  });

  it('rejects a document with no frontmatter fence', () => {
    expect(() => parseSkillMarkdown('just some text')).toThrow(SkillMarkdownError);
  });

  it('rejects an unterminated frontmatter block', () => {
    expect(() => parseSkillMarkdown('---\nname: x\n')).toThrow(/not terminated/);
  });

  it('rejects a frontmatter line that is not a key/value pair', () => {
    expect(() => parseSkillMarkdown('---\nname: x\nnot a pair\n---\n')).toThrow(
      /is not a 'key: value' pair/,
    );
  });

  it('rejects a missing or empty name', () => {
    expect(() => parseSkillMarkdown('---\ndescription: no name\n---\n')).toThrow(/non-empty 'name'/);
    expect(() => parseSkillMarkdown('---\nname:   \n---\n')).toThrow(/non-empty 'name'/);
  });

  it('rejects a name past the length the server enforces', () => {
    // The mirror exists so this is caught in the dialog rather than arriving as
    // a failed save from the far side of the round trip.
    const tooLong = 'a'.repeat(NAME_MAX_LENGTH + 1);
    expect(() => parseSkillMarkdown(`---\nname: ${tooLong}\n---\n`)).toThrow(/the limit is 200/);
    const atLimit = 'a'.repeat(NAME_MAX_LENGTH);
    expect(parseSkillMarkdown(`---\nname: ${atLimit}\n---\n`).name).toBe(atLimit);
  });
});

describe('composeSkillMarkdown', () => {
  it('produces a document the parser reads back field-for-field', () => {
    const draft = { name: 'round', description: 'A description.', body: '# Body\n\ntext' };
    expect(parseSkillMarkdown(composeSkillMarkdown(draft))).toEqual(draft);
  });

  it('keeps a value that is itself quoted, by quoting it the other way', () => {
    const draft = { name: 'q', description: '"already quoted"', body: 'b' };
    expect(parseSkillMarkdown(composeSkillMarkdown(draft)).description).toBe('"already quoted"');
  });

  it('flattens a newline pasted into a frontmatter field', () => {
    const draft = { name: 'n', description: 'line one\nline two', body: 'b' };
    const composed = composeSkillMarkdown(draft);
    expect(composed).toContain('description: line one line two');
    expect(parseSkillMarkdown(composed).name).toBe('n');
  });

  it('emits a parseable scaffold', () => {
    expect(parseSkillMarkdown(skillScaffold('new-skill', 'What it teaches.')).name).toBe(
      'new-skill',
    );
  });
});

describe('IS8 — the editor round-trip law', () => {
  it.each(Object.keys(CORPUS))(
    'open → view → save with no edits emits %s byte-identically',
    (key) => {
      const stored = CORPUS[key];
      const draft = parseSkillMarkdown(stored);
      expect(skillDraftDirty(stored, draft)).toBe(false);
      expect(skillContentToSave(stored, draft)).toBe(stored);
    },
  );

  it('proves the law is not just compose∘parse — these documents do not survive that', () => {
    // If compose∘parse were identity the law would be trivial. It is not:
    // unknown keys, comments and body padding are all dropped. Naming the
    // cases here is what stops someone "simplifying" the save path.
    for (const key of ['humanizerShaped', 'oddSpacing', 'commentedFrontmatter', 'crlf']) {
      const stored = CORPUS[key];
      expect(composeSkillMarkdown(parseSkillMarkdown(stored))).not.toBe(stored);
    }
  });

  it('normalizes only once an edit actually happens', () => {
    const stored = CORPUS.humanizerShaped;
    const edited = { ...parseSkillMarkdown(stored), body: 'Rewritten body.' };
    expect(skillDraftDirty(stored, edited)).toBe(true);
    const saved = skillContentToSave(stored, edited);
    expect(saved).not.toBe(stored);
    expect(parseSkillMarkdown(saved).body).toBe('Rewritten body.');
    // Documented loss: the extra keys go, and only now.
    expect(saved).not.toContain('version: 2.8.2');
  });

  it('treats a draft over unparseable stored content as a change', () => {
    expect(skillDraftDirty('not a skill', { name: 'a', description: '', body: '' })).toBe(true);
  });

  it('sees a name or description edit as a change', () => {
    const stored = CORPUS.minimal;
    const parsed = parseSkillMarkdown(stored);
    expect(skillDraftDirty(stored, { ...parsed, name: 'renamed' })).toBe(true);
    expect(skillDraftDirty(stored, { ...parsed, description: 'Changed.' })).toBe(true);
  });
});
