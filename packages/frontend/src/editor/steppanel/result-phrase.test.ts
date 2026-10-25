import { describe, expect, it } from 'vitest';

import { recordLocation, resultPhrase } from './result-phrase';

describe('resultPhrase (redesign O1)', () => {
  it('says what the step did, in its words', () => {
    expect(resultPhrase('tamtree.records_find', 1, false)).toBe('1 record found');
    expect(resultPhrase('tamtree.records_find', 0, false)).toBe('No records found');
    expect(resultPhrase('tamtree.slack_post_message', 1, false)).toBe('Message sent');
  });

  it('never claims a dry run sent anything', () => {
    expect(resultPhrase('tamtree.slack_post_message', 1, true)).toBe('Message ready, not sent (dry run)');
    expect(resultPhrase('tamtree.records_add', 2, true)).toBe('2 records ready to add (dry run)');
  });

  it('falls back to N items for a type with no phrase', () => {
    expect(resultPhrase('acme.thing', 3, false)).toBe('3 items');
    expect(resultPhrase(undefined, 1, false)).toBe('1 item');
  });
});

describe('recordLocation (redesign O4)', () => {
  const item = (record: unknown) => ({ json: { Title: 'x', _record: record } });

  it('reads the sheet and row from _record', () => {
    expect(
      recordLocation(item({ source: 'google_sheets', location: { spreadsheet: 'abc', sheet: 'Sheet1' }, id: null, key_column: null, hint: 2 })),
    ).toBe('Sheet1 · Row 2');
  });

  it('prefers a key column over a row number', () => {
    expect(
      recordLocation(item({ source: 'google_sheets', location: { sheet: 'Leads' }, id: 'L-7', key_column: 'ID', hint: 9 })),
    ).toBe('Leads · ID L-7');
  });

  it('is null for an item with no envelope', () => {
    expect(recordLocation({ json: { Title: 'x' } })).toBeNull();
    expect(recordLocation(item('nope'))).toBeNull();
  });
});
