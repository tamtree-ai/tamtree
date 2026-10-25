import { describe, expect, it } from 'vitest';

import { stepSummary, summaryText } from './step-summary';

const say = (type: string, params: Record<string, unknown>) => {
  const parts = stepSummary(type, params);
  return parts ? summaryText(parts) : null;
};

describe('stepSummary (redesign S5)', () => {
  it('says what Find records will read', () => {
    expect(
      say('tamtree.records_find', {
        location: { spreadsheet: 'https://x', sheet: 'Sheet1' },
        filters: [{ column: 'Title', op: 'eq', value: '{{ topic }}' }],
      }),
    ).toBe('Finds up to 100 rows in Sheet1 where Title is {{ topic }}. Nothing is changed.');
    expect(
      say('tamtree.records_find', {
        location: { sheet: 'Leads' },
        limit: 0,
        match: 'any',
        filters: [
          { column: 'Status', op: 'is_empty' },
          { column: 'Owner', op: 'eq', value: 'Ada' },
        ],
      }),
    ).toBe('Finds every row in Leads where Status is empty or Owner is Ada. Nothing is changed.');
  });

  it('counts a single row as one', () => {
    expect(say('tamtree.records_find', { location: { sheet: 'Sheet1' }, limit: 1 })).toBe(
      'Finds the first row in Sheet1. Nothing is changed.',
    );
  });

  it('says nothing it cannot say truly yet', () => {
    expect(say('tamtree.records_find', { location: {} })).toBeNull();
    expect(say('tamtree.http_request', {})).toBeNull();
    expect(say('tamtree.set', { fields: {} })).toBeNull();
    expect(say('acme.unknown', {})).toBeNull();
  });

  it('covers HTTP, Chat, Set Fields and Code', () => {
    expect(say('tamtree.http_request', { method: 'post', url: 'https://api.x/y' })).toBe(
      'Sends a POST request to https://api.x/y for each input item.',
    );
    expect(say('tamtree.llm_chat', {})).toBe(
      'Sends the prompt to the workspace’s default model for each input item and outputs the reply.',
    );
    expect(say('tamtree.set', { fields: { a: 1, b: 2, c: 3 }, keep_only_set: true })).toBe(
      'Sets a, b and c on every item, dropping every other field.',
    );
    expect(say('tamtree.code', { language: 'javascript' })).toBe(
      'Runs your JavaScript in a sandbox and outputs what it returns.',
    );
  });
});
