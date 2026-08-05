import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Glyph, ICON_NAMES, NodeIcon, hasOwnIcon, iconNameFor } from './node-icons';
import { CATEGORY_TILE } from './tiles';

/* The registered first-party node types, as of this branch. Not imported from
   anywhere — the manifests live in Python — so this list is the frontend's
   record of what it has drawings for. A type added to the product without an
   icon still renders (its category's glyph), and this test says so out loud
   rather than failing mysteriously. */
const REGISTERED_TYPES = [
  'tamtree.manual_trigger',
  'tamtree.webhook_trigger',
  'tamtree.schedule_trigger',
  'tamtree.poll_trigger',
  'tamtree.subworkflow_trigger',
  'tamtree.error_trigger',
  'tamtree.agent',
  'tamtree.agent_step',
  'tamtree.llm_chat',
  'tamtree.classify',
  'tamtree.extract',
  'tamtree.embed',
  'tamtree.retrieve',
  'tamtree.knowledge_search',
  'tamtree.knowledge_upsert',
  'tamtree.knowledge_chunk',
  'tamtree.if',
  'tamtree.switch',
  'tamtree.merge',
  'tamtree.filter',
  'tamtree.wait',
  'tamtree.noop',
  'tamtree.set',
  'tamtree.set_variable',
  'tamtree.split_out',
  'tamtree.aggregate',
  'tamtree.sort',
  'tamtree.approval',
  'tamtree.check',
  'tamtree.slack_post_message',
  'tamtree.gmail_send',
  'tamtree.github_create_issue',
  'tamtree.telegram_send_message',
  'tamtree.notion_create_page',
  'tamtree.google_sheets_append',
  'tamtree.postgres_query',
  'tamtree.s3_put_object',
  'tamtree.s3_get_object',
  'tamtree.s3_list_objects',
  'tamtree.media',
  'tamtree.save_asset',
  'tamtree.load_asset',
  'tamtree.list_assets',
  'tamtree.crew',
  'tamtree.loop',
  'tamtree.subworkflow',
  'tamtree.code',
  'tamtree.http_request',
  'tamtree.respond_to_webhook',
];

describe('node icons', () => {
  it('has its own drawing for every registered node type', () => {
    const missing = REGISTERED_TYPES.filter((type) => !hasOwnIcon(type));
    expect(missing).toEqual([]);
  });

  it('resolves every icon name it hands out', () => {
    for (const type of REGISTERED_TYPES) {
      const name = iconNameFor(type);
      expect(name, type).not.toBeNull();
      expect(ICON_NAMES, type).toContain(name);
    }
  });

  /* A plugin node in a category we ship still gets something meaningful,
     rather than a hole where the icon should be. */
  it('falls back to the category glyph for an unknown type', () => {
    for (const category of Object.keys(CATEGORY_TILE)) {
      const name = iconNameFor('acme.crm.sync', category);
      expect(name, category).not.toBeNull();
      expect(ICON_NAMES, category).toContain(name);
    }
  });

  it('has nothing to draw for an unknown type in an unknown category', () => {
    expect(iconNameFor('acme.crm.sync', 'Acme CRM')).toBeNull();
  });
});

describe('<NodeIcon>', () => {
  it('renders an svg at the requested size', () => {
    const { container } = render(<NodeIcon type="tamtree.loop" size={44} />);
    const svg = container.querySelector('svg')!;
    expect(svg.getAttribute('width')).toBe('44');
    expect(svg.getAttribute('height')).toBe('44');
    // Colour is inherited, so one tile can tint icon and background together.
    expect(svg.getAttribute('stroke')).toBe('currentColor');
  });

  it('never renders blank, even with no manifest and no drawing', () => {
    const { container } = render(<NodeIcon type="acme.crm.sync" size={44} />);
    expect(container.textContent).not.toBe('');
  });

  it('uses the kind glyph when the category is unknown', () => {
    const { container } = render(
      <NodeIcon type="acme.crm.sync" manifest={{ category: 'Acme CRM', kind: 'trigger' }} />,
    );
    expect(container.textContent).toBe('⚡');
  });
});

describe('<Glyph>', () => {
  it('renders nothing for a name it does not know, rather than throwing', () => {
    const { container } = render(<Glyph name="not-a-real-icon" />);
    expect(container.innerHTML).toBe('');
  });
});
