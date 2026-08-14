/**
 * Canvas v4, PR 7 — putting a step *into* a connection.
 *
 * More than any other PR in this set, this one has to be tested here. React
 * Flow renders no edges at all under jsdom — it needs measured handle bounds,
 * and jsdom measures nothing — so hovering a connection, the "+" that appears
 * on it, and the splice the click performs have no unit-test equivalent. The
 * arithmetic behind them is pinned in `edge-insert.test.ts`; that it actually
 * happens is pinned here.
 *
 * The load-bearing assertion is the undo one. A splice is three graph edits at
 * once (add a node, drop an edge, draw two) and the whole point is that it is
 * one *action* — if a single ⌘Z leaves a half-spliced graph behind, the
 * feature is worse than not having it.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr7';

/**
 * T4.3: the node library rail is deleted — every add goes through
 * `AddStepDialog`, opened here from the canvas's own "Add step" button. The
 * card's accessible name is its display name *and* its description, so the
 * match is a prefix; `.first()` covers the step also appearing in the
 * recently-used row.
 */
async function addStep(page: Page, name: string) {
  await page.getByRole('button', { name: 'Add step' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a step' });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('Search all steps').fill(name);
  await dialog.getByRole('button', { name: new RegExp(`^${name}`, 'i') }).first().click();
  await expect(dialog).toBeHidden();
}

/** The editor is ready once its standing add affordance is on screen. */
const addStepButton = (page: Page) => page.getByRole('button', { name: 'Add step' });
const nodes = (page: Page) => page.locator('.react-flow__node');
const edges = (page: Page) => page.locator('.react-flow__edge-path');

/** A trigger wired to one step: the smallest graph with a connection in it. */
async function twoStepFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(addStepButton(page)).toBeVisible();

  await nodes(page).first().click();
  await addStep(page, 'Set Fields');
  await expect(nodes(page)).toHaveCount(2);
  await expect(edges(page)).toHaveCount(1);
}

/** Put the pointer on the connection, which is what arms the affordance. */
async function hoverEdge(page: Page) {
  const box = (await edges(page).first().boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  return page.getByRole('button', { name: /Insert a step between/ });
}

async function insert(page: Page, search: string, name: RegExp) {
  const plus = await hoverEdge(page);
  await expect(plus).toBeVisible();
  await plus.click();
  const panel = page.getByRole('dialog', { name: /Insert a step between/ });
  await expect(panel).toBeVisible();
  await panel.getByLabel('Search all steps').fill(search);
  await panel.getByRole('button', { name }).click();
  await expect(panel).toHaveCount(0);
}

test.describe('canvas v4 edge insert', () => {
  test('a connection offers a "+" on hover, and names both ends when clicked', async ({ page }) => {
    await twoStepFlow(page);
    const plus = await hoverEdge(page);
    await expect(plus).toBeVisible();
    // The affordance is hidden, not absent, until hovered — so this checks it
    // is actually painted rather than merely present in the DOM.
    await expect(plus).toHaveCSS('opacity', '1');
    await page.screenshot({ path: `${SHOT_DIR}/edge-hover.png` });

    await plus.click();
    // The title says which connection, using the ids the tiles are labelled
    // with, so there is no doubt about *where* the step is going.
    const panel = page.getByRole('dialog', { name: /Insert a step between .+ and .+/ });
    await expect(panel).toBeVisible();
    await page.waitForTimeout(300); // let the panel finish arriving
    await page.screenshot({ path: `${SHOT_DIR}/insert-picker.png` });
  });

  test('moving off the connection puts the "+" away', async ({ page }) => {
    await twoStepFlow(page);
    const plus = await hoverEdge(page);
    await expect(plus).toHaveCSS('opacity', '1');
    await page.mouse.move(40, 600);
    await expect(plus).toHaveCSS('opacity', '0');
  });

  test('splices the step in and rewires both halves', async ({ page }) => {
    await twoStepFlow(page);
    const before = await edges(page).first().getAttribute('id');
    await insert(page, 'sort', /^Sort/);

    await expect(nodes(page)).toHaveCount(3);
    await expect(edges(page)).toHaveCount(2);
    // The connection it was dropped into is gone — not left alongside the new
    // ones, which would fan the source out in parallel instead of chaining.
    await expect(page.locator(`.react-flow__edge[data-id="${before}"]`)).toHaveCount(0);
    // And the step you just placed is the one the inspector is showing.
    await expect(page.locator('aside').last().locator('header')).toContainText('Sort');
    await page.waitForTimeout(500); // the entrance animations finish
    await page.screenshot({ path: `${SHOT_DIR}/spliced.png` });
  });

  /* Regression, and the reason this file exists. The tile's entrance animation
     was first written as a `transform` on the node's outer element — the same
     element React Flow measures each handle's offset within. It measured a
     tile caught at scale(0.6), recorded the handles ~11px inside the tile, and
     anchored the incoming connection there *permanently*: the arrowhead ended
     up buried under the tile it was pointing at, on that edge only, surviving
     drags and re-renders. Nothing in jsdom can see any of this — React Flow
     renders no edges there at all — so it is pinned by geometry, here. */
  test('a spliced tile anchors its connections to its own edge, not inside itself', async ({
    page,
  }) => {
    await twoStepFlow(page);
    await insert(page, 'sort', /^Sort/);
    await page.waitForTimeout(600);

    const geometry = await page.evaluate(() => {
      const tiles = [...document.querySelectorAll('.react-flow__node')].map((el) => ({
        id: el.getAttribute('data-id'),
        box: el.getBoundingClientRect(),
      }));
      return [...document.querySelectorAll<SVGPathElement>('.react-flow__edge-path')].map((p) => {
        const ctm = p.getScreenCTM()!;
        const endX = p.getPointAtLength(p.getTotalLength()).matrixTransform(ctm).x;
        // Whichever tile this connection terminates at.
        const tile = tiles.find((t) => endX > t.box.x - 40 && endX < t.box.right)!;
        return { id: p.getAttribute('id'), overlap: endX - tile.box.x };
      });
    });

    expect(geometry).toHaveLength(2);
    for (const { id, overlap } of geometry) {
      // Stops just short of the tile: room for the arrowhead, and never inside.
      expect(overlap, `${id} ends inside its target`).toBeLessThanOrEqual(0);
      expect(overlap, `${id} stops far short of its target`).toBeGreaterThan(-12);
    }
  });

  /* Two steps wired "and then" sit exactly one slot apart, which has no room
     for a third. Without this the new tile lands on top of both its
     neighbours. */
  test('opens a gap by sliding the downstream flow right', async ({ page }) => {
    await twoStepFlow(page);
    const downstream = nodes(page).nth(1);
    const before = (await downstream.boundingBox())!;
    await insert(page, 'sort', /^Sort/);

    const after = (await nodes(page).nth(1).boundingBox())!;
    expect(after.x).toBeGreaterThan(before.x + 60);
    // Nothing overlaps: three tiles, three distinct x bands.
    const boxes = await nodes(page).evaluateAll((els) =>
      els.map((el) => el.getBoundingClientRect()).sort((a, b) => a.x - b.x),
    );
    expect(boxes).toHaveLength(3);
    for (let i = 1; i < boxes.length; i++) {
      expect(boxes[i].x, 'tiles overlap').toBeGreaterThan(boxes[i - 1].right);
    }
  });

  /* The named gate for this PR. A splice is three graph edits in one action;
     if ⌘Z unpicks them one at a time the user is left holding a graph they
     never asked for and did not build. */
  test('one ⌘Z takes the whole splice back', async ({ page }) => {
    await twoStepFlow(page);
    await insert(page, 'sort', /^Sort/);
    await expect(nodes(page)).toHaveCount(3);

    // Blank canvas, well clear of the undo/redo bar in the top-left corner —
    // just to take focus off the inspector so ⌘Z reaches the canvas.
    await page.locator('.react-flow__pane').click({ position: { x: 60, y: 420 } });
    await page.keyboard.press('Meta+z');

    await expect(nodes(page)).toHaveCount(2);
    await expect(edges(page)).toHaveCount(1);
    // Including the shift: the downstream step is back where it started, not
    // one slot to the right of where the user left it.
    const boxes = await nodes(page).evaluateAll((els) =>
      els.map((el) => el.getBoundingClientRect()).sort((a, b) => a.x - b.x),
    );
    expect(boxes[1].x - boxes[0].x).toBeLessThan(220);
  });

  /* An If has `true`/`false` and no `main`, so only the upstream half can be
     wired without guessing which branch the user meant. Guessing is the one
     thing that must not happen: it would look like help and silently change
     what the flow does. */
  test('a branching step wires what it knows and says what it did not', async ({ page }) => {
    await twoStepFlow(page);
    await insert(page, 'if', /^If/);

    await expect(nodes(page)).toHaveCount(3);
    await expect(edges(page)).toHaveCount(1); // upstream half only
    const hint = page.getByRole('status').filter({ hasText: /more than one output/ });
    await expect(hint).toBeVisible();
    await expect(hint).toContainText('If');
    // It names the step left unconnected, not just the one that was inserted.
    await expect(hint).toContainText(/set_\d+/);
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${SHOT_DIR}/branch-hint.png` });

    // It is an unfinished edit, not a notification: it waits rather than
    // timing out and leaving a disconnected flow behind.
    await page.waitForTimeout(1200);
    await expect(hint).toBeVisible();
    await hint.getByRole('button', { name: 'Dismiss' }).click();
    await expect(hint).toHaveCount(0);
  });

  /* "Why can't I put a trigger here?" has to have an answer on screen. A
     silently shorter list makes the user doubt the search instead. */
  test('a trigger is offered, disabled, with the reason', async ({ page }) => {
    await twoStepFlow(page);
    const plus = await hoverEdge(page);
    await plus.click();
    const panel = page.getByRole('dialog', { name: /Insert a step between/ });
    const trigger = panel.getByRole('button', { name: /Manual Trigger/ });
    await expect(trigger).toBeVisible();
    await expect(trigger).toBeDisabled();
    await expect(trigger).toContainText(/trigger starts a flow/);
  });

  test('Escape leaves the connection exactly as it was', async ({ page }) => {
    await twoStepFlow(page);
    const plus = await hoverEdge(page);
    await plus.click();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog', { name: /Insert a step between/ })).toHaveCount(0);
    await expect(nodes(page)).toHaveCount(2);
    await expect(edges(page)).toHaveCount(1);
  });

  test('shots: hover and splice in light and dark', async ({ page }) => {
    await twoStepFlow(page);
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await hoverEdge(page);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/insert-${theme}.png` });
    }
  });
});
