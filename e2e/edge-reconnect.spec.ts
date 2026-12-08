/**
 * Re-aiming a connection that is already on the canvas.
 *
 * Reported from the editor: *"the arrow in workflow edit cannot be dragged once
 * added"*. It could not: `onConnect` was wired and nothing answered for either
 * end of an edge, so React Flow drew no reconnect anchors at all and grabbing an
 * arrow did nothing. Rewiring a step meant deleting the connection and drawing
 * it again.
 *
 * What only a browser can show, and why this spec exists rather than another
 * unit test over `edge-reconnect.ts`: the *reachability* of the grab. The anchor
 * sits on the port, and the port's own handle is painted above it — so the
 * innermost few pixels start a new connection (correctly) and the band outboard
 * of them re-aims the edge. That band is a number in `reconnectRadius`, and a
 * number nobody has dragged is a guess.
 *
 * Drives a running dev stack (`make infra`, API + Vite). No worker needed —
 * nothing here runs.
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;

/** `page.request` carries the UI's session cookie; `X-Tamtree-Client` is the
 *  csrf_guard header every mutating studio call needs (`app.py`). */
const STUDIO = { 'X-Tamtree-Client': 'studio' };

/** trigger → alpha, with beta sitting unwired below it. Built over the API
 *  rather than through the palette: what is under test is the drag, and every
 *  step of building the fixture by hand is a way for the spec to fail for a
 *  reason that has nothing to do with it. */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'trigger', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [80, 200] },
    { id: 'alpha', type: 'tamtree.set', type_version: 1, params: {}, position: [400, 100] },
    { id: 'beta', type: 'tamtree.set', type_version: 1, params: {}, position: [400, 320] },
  ],
  connections: [{ from_node: 'trigger', from_port: 'main', to_node: 'alpha', to_port: 'main' }],
  nodes_in_order: ['trigger', 'alpha', 'beta'],
};

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function openEditor(page: Page): Promise<string> {
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `edge reconnect e2e ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow__node')).toHaveCount(3);
  await expect(page.locator('.react-flow__edge')).toHaveAttribute(
    'data-id',
    'trigger.main->alpha.main',
  );
  return flowId;
}

/** The centre of a node's port handle, in page coordinates. */
async function port(page: Page, nodeId: string, side: 'source' | 'target') {
  const handle = page.locator(`[data-id="${nodeId}"] .react-flow__handle.${side}`).first();
  const box = (await handle.boundingBox())!;
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

const edgeIds = (page: Page) =>
  page.locator('.react-flow__edge').evaluateAll((els) => els.map((e) => e.getAttribute('data-id')));

test('the head of an edge can be dragged onto another step, and it is what saves', async ({
  page,
}) => {
  await login(page);
  const flowId = await openEditor(page);

  // Both ends carry an anchor. Absent before this change — the whole bug.
  await expect(page.locator('.react-flow__edgeupdater')).toHaveCount(2);
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/edge-reconnect-before.png` });

  const head = await port(page, 'alpha', 'target');
  const betaIn = await port(page, 'beta', 'target');

  // Grabbed 12px outboard of the port — where the arrowhead is drawn, and where
  // a person aims. Inside that the port's own handle wins, which is right: that
  // is how a *new* connection is started.
  await page.mouse.move(head.x - 12, head.y);
  await page.mouse.down();
  await page.mouse.move(head.x - 60, head.y + 60, { steps: 8 });
  await page.mouse.move(betaIn.x, betaIn.y, { steps: 16 });
  await page.mouse.up();

  await expect(page.locator('.react-flow__edge')).toHaveCount(1);
  await expect(page.locator('.react-flow__edge')).toHaveAttribute(
    'data-id',
    'trigger.main->beta.main',
  );
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/edge-reconnect-after.png` });

  // The id is the pair of endpoints, so an edge that moved and kept its id would
  // draw one connection and save another. This is that assertion.
  await saveFlow(page);
  await expect
    .poll(async () => {
      const res = await page.request.get(`/api/flows/${flowId}`);
      const body = await res.json();
      return body.definition.connections.map(
        (c: { from_node: string; to_node: string }) => `${c.from_node}->${c.to_node}`,
      );
    })
    .toEqual(['trigger->beta']);
});

test('the tail can be dragged too, and undo puts the edge back', async ({ page }) => {
  await login(page);
  await openEditor(page);

  // Re-aim the *source*: trigger → alpha becomes beta → alpha. Nothing about
  // this end is special, and an implementation that only handled the head would
  // pass every test above.
  const tail = await port(page, 'trigger', 'source');
  const betaOut = await port(page, 'beta', 'source');

  await page.mouse.move(tail.x + 12, tail.y);
  await page.mouse.down();
  await page.mouse.move(tail.x + 60, tail.y + 60, { steps: 8 });
  await page.mouse.move(betaOut.x, betaOut.y, { steps: 16 });
  await page.mouse.up();

  await expect(page.locator('.react-flow__edge')).toHaveAttribute(
    'data-id',
    'beta.main->alpha.main',
  );

  // One discrete edit, so one ⌘Z.
  await page.keyboard.press('Meta+z');
  await expect(page.locator('.react-flow__edge')).toHaveAttribute(
    'data-id',
    'trigger.main->alpha.main',
  );
});

test('a connection dropped on empty canvas stays where it was', async ({ page }) => {
  await login(page);
  await openEditor(page);

  const head = await port(page, 'alpha', 'target');
  await page.mouse.move(head.x - 12, head.y);
  await page.mouse.down();
  await page.mouse.move(head.x - 200, head.y + 200, { steps: 12 });
  await page.mouse.up();

  // Letting go in the wrong place is not a way to delete a connection.
  await expect.poll(() => edgeIds(page)).toEqual(['trigger.main->alpha.main']);
});

test('drawing a new connection from a port still works', async ({ page }) => {
  await login(page);
  await openEditor(page);

  // The regression the anchors could have caused: they sit on the ports, and a
  // grab area that swallowed the handle would have traded one gesture for
  // another rather than adding one.
  const out = await port(page, 'alpha', 'source');
  const betaIn = await port(page, 'beta', 'target');
  await page.mouse.move(out.x, out.y);
  await page.mouse.down();
  await page.mouse.move(betaIn.x, betaIn.y, { steps: 16 });
  await page.mouse.up();

  await expect
    .poll(() => edgeIds(page))
    .toEqual(['trigger.main->alpha.main', 'alpha.main->beta.main']);
});
