import { describe, expect, it } from 'vitest';

import { readSchemaProps } from './tool-schema';

describe('readSchemaProps', () => {
  it('reads name, type, description and required from a well-formed schema', () => {
    const props = readSchemaProps({
      type: 'object',
      properties: {
        repo: { type: 'string', description: 'The repository slug' },
        limit: { type: 'integer', description: 'Max results' },
      },
      required: ['repo'],
    });
    expect(props).toEqual([
      { name: 'repo', type: 'string', description: 'The repository slug', required: true },
      { name: 'limit', type: 'integer', description: 'Max results', required: false },
    ]);
  });

  it('returns an empty list when properties is missing', () => {
    expect(readSchemaProps({})).toEqual([]);
  });

  it('returns an empty list when properties is null', () => {
    expect(readSchemaProps({ properties: null })).toEqual([]);
  });

  it('returns an empty list when properties is not an object', () => {
    expect(readSchemaProps({ properties: 'nope' })).toEqual([]);
  });

  it('falls back to "any" when a property has no type or a non-string type', () => {
    const props = readSchemaProps({ properties: { x: {}, y: { type: 42 } } });
    expect(props.map((p) => p.type)).toEqual(['any', 'any']);
  });

  it('falls back to an empty description when missing or non-string', () => {
    const props = readSchemaProps({ properties: { x: { description: 7 }, y: {} } });
    expect(props.map((p) => p.description)).toEqual(['', '']);
  });

  it('does not crash when a property value itself is null', () => {
    expect(readSchemaProps({ properties: { x: null } })).toEqual([
      { name: 'x', type: 'any', description: '', required: false },
    ]);
  });

  it('treats a missing or non-array `required` as no required props', () => {
    expect(readSchemaProps({ properties: { x: {} }, required: 'repo' })).toEqual([
      { name: 'x', type: 'any', description: '', required: false },
    ]);
  });
});
