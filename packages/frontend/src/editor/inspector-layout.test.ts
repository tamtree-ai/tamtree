import { describe, expect, it } from 'vitest';

import {
  INSPECTOR_PEEK_CLASS,
  INSPECTOR_PEEK_PX,
  isExpandedInspector,
  sidePanelOccupant,
  type SidePanelState,
} from './inspector-layout';

const base: SidePanelState = {
  configFacet: false,
  selectedMember: false,
  selectedNode: false,
  showCrewChat: false,
  showComposer: true,
};

describe('sidePanelOccupant', () => {
  it('gives the cell to a config facet ahead of everything else', () => {
    expect(
      sidePanelOccupant({ ...base, configFacet: true, selectedMember: true, selectedNode: true }),
    ).toBe('config');
  });

  it('gives a selected member the cell ahead of a selected node', () => {
    expect(sidePanelOccupant({ ...base, selectedMember: true, selectedNode: true })).toBe('member');
  });

  it('is the node inspector while a step is selected, on either flow type', () => {
    expect(sidePanelOccupant({ ...base, selectedNode: true })).toBe('node');
    expect(sidePanelOccupant({ ...base, selectedNode: true, showCrewChat: true })).toBe('node');
  });

  it('falls back to the chat panels when nothing is selected', () => {
    expect(sidePanelOccupant(base)).toBe('chat');
    expect(sidePanelOccupant({ ...base, showComposer: false, showCrewChat: true })).toBe('chat');
  });

  it('is the docked placeholder for a caller with no chat panel and no selection', () => {
    expect(sidePanelOccupant({ ...base, showComposer: false })).toBe('node-empty');
  });
});

describe('isExpandedInspector', () => {
  it('is true only for a selected step — the placeholder stays a column', () => {
    expect(isExpandedInspector('node')).toBe(true);
    expect(isExpandedInspector('node-empty')).toBe(false);
    expect(isExpandedInspector('chat')).toBe(false);
    expect(isExpandedInspector('member')).toBe(false);
    expect(isExpandedInspector('config')).toBe(false);
  });
});

describe('the peek', () => {
  // Tailwind needs the literal in the class string, so the constant and the
  // class can drift apart silently. They cannot drift past this.
  it('places the panel at the peek it documents', () => {
    expect(INSPECTOR_PEEK_CLASS).toContain(`left-[${INSPECTOR_PEEK_PX}px]`);
  });

  it('gives the peek up below the portrait-tablet break', () => {
    expect(INSPECTOR_PEEK_CLASS).toContain('max-lg:left-0');
  });
});
