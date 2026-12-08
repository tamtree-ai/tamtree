import { describe, expect, it } from 'vitest';

import {
  dottedPath,
  fieldDragKey,
  resolveFieldDragKey,
  resolveFieldDragKeyLoose,
  type Catalog,
  type CatalogField,
  type CatalogStep,
} from './catalog';

function field(partial: Partial<CatalogField> & { path: string; label?: string }): CatalogField {
  return { id: partial.path, label: partial.label ?? partial.path, type: 'string', depth: 0, ...partial };
}

function step(partial: Partial<CatalogStep> & { id: string; fields: CatalogField[] }): CatalogStep {
  return {
    name: partial.id,
    kindLabel: '',
    manifest: { category: '', kind: 'action' },
    direct: false,
    live: false,
    ...partial,
  };
}

describe('fieldDragKey / resolveFieldDragKey', () => {
  const catalog: Catalog = {
    steps: [step({ id: 'fetch_user', fields: [field({ id: 'email', path: '["email"]', label: 'email' })] })],
  };

  it('round-trips a step and field back through their own key', () => {
    const key = fieldDragKey('fetch_user', 'email');
    expect(key).toBe('fetch_user::email');
    expect(resolveFieldDragKey(catalog, key)).toEqual({
      step: catalog.steps[0],
      field: catalog.steps[0].fields[0],
    });
  });

  it('resolves to null for a step no longer in the catalogue', () => {
    expect(resolveFieldDragKey(catalog, fieldDragKey('gone', 'email'))).toBeNull();
  });

  it('resolves to null for a field no longer on that step', () => {
    expect(resolveFieldDragKey(catalog, fieldDragKey('fetch_user', 'gone'))).toBeNull();
  });

  it('resolves to null for a malformed key', () => {
    expect(resolveFieldDragKey(catalog, 'not-a-key')).toBeNull();
  });
});

describe('dottedPath', () => {
  it('turns an expression subscript path into the dotted one', () => {
    expect(dottedPath('["company"]["name"]')).toBe('company.name');
    expect(dottedPath('["items"][0]["sku"]')).toBe('items[0].sku');
    expect(dottedPath('company.name')).toBeNull();
  });
});

describe('resolveFieldDragKeyLoose', () => {
  const catalog: Catalog = {
    steps: [
      {
        id: 'trigger',
        name: 'trigger',
        kindLabel: '',
        manifest: { category: '', kind: 'trigger' },
        direct: true,
        live: true,
        fields: [{ id: 'number1', label: 'number1', path: '["number1"]', type: 'integer', depth: 0 }],
      },
    ],
  };

  it("resolves the Input pane's expression-keyed field in Code's dotted catalogue", () => {
    expect(resolveFieldDragKeyLoose(catalog, 'trigger::["number1"]')?.field.id).toBe('number1');
    expect(resolveFieldDragKeyLoose(catalog, 'trigger::number1')?.field.id).toBe('number1');
    expect(resolveFieldDragKeyLoose(catalog, 'trigger::["nope"]')).toBeNull();
  });
});
