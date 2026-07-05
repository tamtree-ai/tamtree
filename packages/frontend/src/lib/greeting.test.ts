import { describe, expect, it } from 'vitest';
import { greeting } from './greeting';

describe('greeting', () => {
  it('includes the product name', () => {
    expect(greeting('Tamtree')).toContain('Tamtree');
  });
});
