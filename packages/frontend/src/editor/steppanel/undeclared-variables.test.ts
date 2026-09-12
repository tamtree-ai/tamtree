import { describe, expect, it } from 'vitest';

import {
  assignmentMap,
  isDeclarableName,
  nearestDeclared,
  renameAssignment,
  undeclaredAssignments,
} from './undeclared-variables';

describe('undeclaredAssignments', () => {
  it('names every written variable the flow does not declare, in row order', () => {
    const params = { assignments: { b: '1', declared: '2', a: '3' } };
    expect(undeclaredAssignments(params, ['declared'])).toEqual(['b', 'a']);
  });

  it('ignores a row that has not been named yet', () => {
    // Clicking "add a variable" leaves an empty key on screen; a warning under
    // a row nobody has typed into yet would fire on every add.
    expect(undeclaredAssignments({ assignments: { '': 'x', '  ': 'y' } }, [])).toEqual([]);
  });

  it('holds its tongue on any other shape', () => {
    expect(undeclaredAssignments(null, [])).toEqual([]);
    expect(undeclaredAssignments({ assignments: 'raw json still being typed' }, [])).toEqual([]);
    expect(undeclaredAssignments({ assignments: ['a'] }, [])).toEqual([]);
    expect(assignmentMap({})).toBeNull();
  });
});

describe('isDeclarableName', () => {
  it('accepts what VariableSpec accepts and nothing else', () => {
    expect(isDeclarableName('test_var')).toBe(true);
    expect(isDeclarableName('_x9')).toBe(true);
    expect(isDeclarableName('my-var')).toBe(false);
    expect(isDeclarableName('9lives')).toBe(false);
  });
});

describe('nearestDeclared', () => {
  it('spots the typo the author almost certainly made', () => {
    expect(nearestDeclared('postive_reviews', ['positive_reviews'])).toBe('positive_reviews');
    expect(nearestDeclared('Draft_Ready', ['draft_ready'])).toBe('draft_ready');
  });

  it('suggests nothing for a name that is simply new', () => {
    expect(nearestDeclared('summary', ['draft_ready', 'attempts'])).toBeNull();
  });

  it('suggests nothing for a name that is already declared', () => {
    expect(nearestDeclared('draft_ready', ['draft_ready', 'draft_read'])).toBeNull();
  });

  it('stays quiet on short names, where one edit is a different word', () => {
    expect(nearestDeclared('a', ['b'])).toBeNull();
    expect(nearestDeclared('sum', ['sun'])).toBe('sun'); // three chars, one edit
    expect(nearestDeclared('total', ['tidal'])).toBeNull(); // five chars, two edits
  });

  it('picks the closest when several are near', () => {
    expect(nearestDeclared('draft_red', ['draft_ready', 'draft_read'])).toBe('draft_read');
  });
});

describe('renameAssignment', () => {
  it('keeps the row where it was, with the value it had', () => {
    expect(renameAssignment({ assignments: { a: '1', typo: '2', z: '3' } }, 'typo', 'fixed')).toEqual(
      { a: '1', fixed: '2', z: '3' },
    );
    expect(Object.keys(renameAssignment({ assignments: { a: '1', typo: '2' } }, 'typo', 'fixed'))).toEqual([
      'a',
      'fixed',
    ]);
  });
});
