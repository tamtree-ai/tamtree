import { describe, expect, it } from 'vitest';

import { directReadHint } from './direct-read';

const direct = { id: 'webhook_trigger_12', name: 'webhook_trigger_12' };

describe('directReadHint (§G4)', () => {
  it('names the direct read for a row that only repeats what items already carries', () => {
    expect(directReadHint('{{ $node("webhook_trigger_12").json["number1"] }}', direct)).toEqual({
      stepName: 'webhook_trigger_12',
      accessor: 'items[0]["json"]["number1"]',
    });
  });

  it('keeps a nested path intact', () => {
    expect(
      directReadHint('{{ $node("webhook_trigger_12").json["customer"]["name"] }}', direct)
        ?.accessor,
    ).toBe('items[0]["json"]["customer"]["name"]');
  });

  it('says nothing about an earlier step — that row is the only way to reach it', () => {
    expect(directReadHint('{{ $node("fetch_user").json["email"] }}', direct)).toBeNull();
  });

  it('says nothing when the reference is only part of the value', () => {
    // `items[0]["json"]["number1"]` is not a substitute for "Hi <name>": the
    // row is doing composition the sandbox would have to redo.
    expect(directReadHint('Hi {{ $node("webhook_trigger_12").json["name"] }}', direct)).toBeNull();
  });

  it('says nothing for a literal, a variable, or any other expression', () => {
    expect(directReadHint('5', direct)).toBeNull();
    expect(directReadHint("{{ $vars['retries'] }}", direct)).toBeNull();
    expect(directReadHint('{{ 1 + 1 }}', direct)).toBeNull();
    expect(directReadHint('{{ $json["number1"] }}', direct)).toBeNull();
  });

  it('says nothing when there is no upstream step at all', () => {
    expect(directReadHint('{{ $node("x").json["y"] }}', undefined)).toBeNull();
  });

  it('says nothing about a non-string value', () => {
    expect(directReadHint(5, direct)).toBeNull();
    expect(directReadHint(null, direct)).toBeNull();
  });
});
