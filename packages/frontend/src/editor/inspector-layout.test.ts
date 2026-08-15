import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

import {
  FLOAT_BOTTOM_CLASS,
  FLOAT_INSET_CLASS,
  FLOAT_INSET_PX,
  FLOAT_TOP_CLASS,
  INSPECTOR_DRAWER_CLASS,
  INSPECTOR_FORM_MAX_PX,
  INSPECTOR_FORM_MIN_PX,
  INSPECTOR_MAX_PX,
  INSPECTOR_MIN_PX,
  INSPECTOR_VW,
  INSPECTOR_WIDTH_CLASS,
  inspectorWidthPx,
  isStepInspector,
  sidePanelOccupant,
  type SidePanelState,
} from './inspector-layout';

const tokens = readFileSync(resolve(process.cwd(), 'src/editor/tokens.css'), 'utf8');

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

describe('isStepInspector', () => {
  it('is true only for a selected step — the placeholder is not the step panel', () => {
    expect(isStepInspector('node')).toBe(true);
    expect(isStepInspector('node-empty')).toBe(false);
    expect(isStepInspector('chat')).toBe(false);
    expect(isStepInspector('member')).toBe(false);
    expect(isStepInspector('config')).toBe(false);
  });
});

describe('the inspector width', () => {
  /* Three consumers, one number, and none of them can read another: the class,
     the CSS keyframe that opens from zero *to* it, and the JS the canvas uses
     to slide itself by it. This is what holds them together. */
  it('is one custom property, declared as the clamp the constants describe', () => {
    expect(INSPECTOR_WIDTH_CLASS).toBe('w-[var(--inspector-w)]');
    expect(tokens).toContain(
      `--inspector-w: clamp(${INSPECTOR_MIN_PX}px, ${INSPECTOR_VW}vw, ${INSPECTOR_MAX_PX}px);`,
    );
  });

  it('opens from nothing to that same property, in one short beat', () => {
    expect(INSPECTOR_DRAWER_CLASS).toContain('inspectorDrawerIn');
    expect(INSPECTOR_DRAWER_CLASS).toContain('var(--motion-duration-short)');
    const keyframe = tokens.slice(tokens.indexOf('@keyframes inspectorDrawerIn'));
    expect(keyframe).toContain('width: 0;');
    expect(keyframe).toContain('width: var(--inspector-w);');
  });

  it('is about three tenths of the screen, floored and capped at readable widths', () => {
    expect(INSPECTOR_VW).toBe(30);
    expect(INSPECTOR_MIN_PX).toBeLessThan(INSPECTOR_MAX_PX);
  });

  /* The column carries a card, not a form: floor it at the form's own minimum
     and the inset eats into that minimum from both sides. */
  /* One gutter for everything that floats — the card, the focus-mode pills,
     the identity pill, the banners, the minimap and zoom bar. One of them
     sitting further in than the rest reads as a mistake, not as emphasis. */
  it('draws every gutter from one number', () => {
    const step = FLOAT_INSET_PX / 4; // Tailwind's 4px scale
    expect(FLOAT_INSET_CLASS).toBe(`p-${step}`);
    expect(FLOAT_TOP_CLASS).toBe(`top-${step}`);
    expect(FLOAT_BOTTOM_CLASS).toBe(`bottom-${step}`);
  });

  it('bounds the panel box wide enough for the form *and* its gutter', () => {
    expect(INSPECTOR_MIN_PX).toBe(INSPECTOR_FORM_MIN_PX + 2 * FLOAT_INSET_PX);
    expect(INSPECTOR_MAX_PX).toBe(INSPECTOR_FORM_MAX_PX + 2 * FLOAT_INSET_PX);
  });

  /* The canvas asks for this width *before* the drawer has finished arriving,
     so it can frame the step against the column it is about to have and move at
     the same time. The JS therefore has to agree with the CSS across the whole
     range, not just in the middle of it. */
  it('computes the same width the clamp would, at and past both ends', () => {
    expect(inspectorWidthPx(1440)).toBe(432); // 30vw, between the bounds
    expect(inspectorWidthPx(600)).toBe(INSPECTOR_MIN_PX); // 40vw is under the floor
    expect(inspectorWidthPx(4000)).toBe(INSPECTOR_MAX_PX); // and over the cap
  });
});
