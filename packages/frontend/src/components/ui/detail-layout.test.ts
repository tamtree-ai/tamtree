import { describe, expect, it } from 'vitest';

import {
  DETAIL_GRID,
  DETAIL_GRID_COLUMNS,
  DETAIL_PAGE_WRAPPER,
} from './detail-layout';

describe('the detail grid', () => {
  it('is expressible as classes, so a query can reach it', () => {
    // It used to exist only as `style={{ gridTemplateColumns: … }}`. An inline
    // style is reachable by no media query and no Tailwind breakpoint, so a
    // page that wanted the columns to stack had to fork the constant — and
    // four private forks of this exact string is what the tree contained.
    expect(DETAIL_GRID).toContain('grid-cols-1');
    expect(DETAIL_GRID).toContain('@[880px]/detail:grid-cols-');
  });

  it('keeps the mandatory zero minimum on the editor track', () => {
    // Not stylistic. A bare `1fr` takes its minimum from content min-width,
    // and a Row's `nowrap` truncated meta blew this layout to ~7700px at a
    // 1440px viewport once already.
    expect(DETAIL_GRID).toContain('minmax(0,760px)');
    expect(DETAIL_GRID_COLUMNS).toContain('minmax(0, 760px)');
  });

  it('names the container it queries, on the wrapper that is that container', () => {
    // A container query on an element cannot depend on that element's own
    // size, so the two constants have to be used together or neither works.
    expect(DETAIL_PAGE_WRAPPER).toContain('@container/detail');
    expect(DETAIL_GRID).toContain('/detail:');
  });
});
