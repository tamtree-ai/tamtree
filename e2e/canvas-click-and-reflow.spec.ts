/**
 * The 2026-08-22 canvas fixes, in a real browser.
 *
 * Every one of these is a question jsdom cannot answer. It computes no styles,
 * so it cannot say React Flow's multi-selection box is invisible; it lays
 * nothing out, so it cannot say an expanded frame stopped covering the steps
 * after it or that a tile's name sits inside the frame; and it cannot deliver
 * the click batches React Flow turns into a selection change.
 *
 * Reuses `canvas-inline-subflows-a.spec.ts`'s fixture shape — a parent with a
 * loop step and a sub-workflow step, both pointing at one child — stamped with
 * `Date.now()` so it stays idempotent against the persistent dev DB.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const STUDIO = { 'X-Tamtree-Client': 'studio' };

/** Small, so the auto-fit lands on a zoom where a tile is a real target. */
const CHILD_STEPS = 4;

function childDefinition() {
  const nodes = [
    { id: 'start', type: 'tamtree.subworkflow_trigger', type_version: 1, params: {}, position: [0, 0] },
    ...Array.from({ length: CHILD_STEPS - 1 }, (_, i) => ({
      id: `shape_${i + 1}`,
      type: 'tamtree.set',
      type_version: 1,
      params: {},
      position: [220 * (i + 1), 0],
    })),
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [{ from_node: 'start', from_port: 'main', to_node: 'shape_1', to_port: 'main' }],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/* A row, so "the steps after the sub-workflow" is a thing that exists: the
   loop sits between `greet` and `store`, and expanding it used to paint over
   `store` completely. */
function parentDefinition(childId: string) {
  const nodes = [
    { id: 'trigger_1', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [0, 0] },
    { id: 'greet', type: 'tamtree.set', type_version: 1, params: {}, position: [260, 0] },
    { id: 'each_ticket', type: 'tamtree.loop', type_version: 1, params: { flow_id: childId }, position: [520, 0] },
    { id: 'store', type: 'tamtree.set', type_version: 1, params: {}, position: [780, 0] },
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [
      { from_node: 'trigger_1', from_port: 'main', to_node: 'greet', to_port: 'main' },
      { from_node: 'greet', from_port: 'main', to_node: 'each_ticket', to_port: 'main' },
    ],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

const created: string[] = [];

async function openFixture(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const stamp = Date.now();
  const child = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Child (canvas fixes e2e ${stamp})`, definition: childDefinition() },
  });
  expect(child.status(), await child.text()).toBe(201);
  const childId = (await child.json()).id as string;
  created.push(childId);

  const parent = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Parent (canvas fixes e2e ${stamp})`, definition: parentDefinition(childId) },
  });
  expect(parent.status(), await parent.text()).toBe(201);
  const parentId = (await parent.json()).id as string;
  created.push(parentId);

  await page.goto(`/flows/${parentId}/edit`);
  await expect(page.locator('.react-flow__node')).toHaveCount(4);
}

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

/** A node's position in **flow** coordinates, straight off the transform React
 *  Flow writes on the node element. Flow space, not screen space, so it is
 *  comparable across a `fitView` — which is the whole difficulty with asserting
 *  anything positional on a canvas that reframes itself. */
async function nodePos(page: Page, id: string): Promise<{ x: number; y: number }> {
  return tile(page, id).evaluate((el) => {
    const match = /translate\(([-\d.]+)px,\s*([-\d.]+)px\)/.exec((el as HTMLElement).style.transform);
    if (!match) throw new Error(`no transform on ${el.getAttribute('data-id')}`);
    return { x: Number(match[1]), y: Number(match[2]) };
  });
}

/** The canvas's current zoom, for turning a screen drag into a flow distance. */
async function zoomOf(page: Page): Promise<number> {
  return page
    .locator('.react-flow__viewport')
    .evaluate((el) => new DOMMatrixReadOnly(getComputedStyle(el).transform).a);
}
const pane = (page: Page) => page.locator('.react-flow__pane');
const panel = (page: Page) => page.getByTestId('inspector-panel');

async function fitAll(page: Page) {
  await page.getByRole('button', { name: 'Fit' }).click();
  await page.waitForTimeout(350);
}

/** Blank pane: high and to the left, which is clear of the step row, of every
 *  floating cluster, and — the one that bit — of the step panel, which floats
 *  over the right of the canvas whenever it is open. */
async function blank(page: Page): Promise<{ x: number; y: number }> {
  const box = (await pane(page).boundingBox())!;
  return { x: box.x + 140, y: box.y + 90 };
}

/** Expand `each_ticket` into its frame and wait for the child to be drawn. */
async function expandLoop(page: Page) {
  await tile(page, 'each_ticket').getByRole('button', { name: /expand/i }).click();
  await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(
    CHILD_STEPS,
  );
  await page.waitForTimeout(400); // the auto-fit
}

test.describe('canvas click, selection and reflow fixes (2026-08-22)', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page);
  });

  test.afterEach(async ({ page }) => {
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  test('a single click selects a step and does not open its panel', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').click();

    await expect(tile(page, 'greet')).toHaveClass(/selected/);
    // Selected, and the drawer stayed shut.
    await expect(panel(page)).not.toHaveAttribute('data-open', 'true');
  });

  test('double-click opens the panel, and so does the tile’s pencil', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');

    await page.getByRole('button', { name: 'Close the step panel' }).click();
    await expect(panel(page)).not.toHaveAttribute('data-open', 'true');

    // The pencil, which is the other way in and has to survive the single-click
    // change — it is on a tile that is already selected.
    await tile(page, 'greet').getByTestId('node-edit').click();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
  });

  test('a single click never flashes the panel open', async ({ page }) => {
    /* The drawer's arrival keyframe animates `width: 0 → --inspector-w`, and it
       used to be applied whether or not the panel was open — so a panel
       mounting *closed* still played the opening animation and snapped back.
       `data-open` was false throughout, which is why every jsdom test passed:
       the flash was pure CSS. Sampled over time rather than asserted once,
       because a flash is by definition not visible at either end. */
    await fitAll(page);
    await tile(page, 'greet').click();

    const widths: number[] = [];
    for (let i = 0; i < 12; i += 1) {
      widths.push(
        await page.evaluate(() => {
          const el = document.querySelector('[data-testid="inspector-panel"]');
          return el ? Math.round(el.getBoundingClientRect().width) : 0;
        }),
      );
      await page.waitForTimeout(40);
    }
    expect(Math.max(...widths), `widths: ${widths.join(',')}`).toBeLessThan(8);
  });

  test('the panel stays on the step it was opened for', async ({ page }) => {
    /* A panel is opened deliberately, for one step, and it holds that step while
       the canvas is used around it. It has been wrong in both directions: it
       used to *follow* the selection (so a click swapped the whole panel), then
       it *closed* on a click elsewhere. Neither is what configuring a step while
       reading its neighbours needs. */
    await fitAll(page);
    await tile(page, 'greet').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    await expect(page.getByRole('button', { name: /Rename this step \(currently greet\)/ })).toBeVisible();

    await tile(page, 'trigger_1').click();
    await page.waitForTimeout(600);
    // Open, and still on `greet` — the click selected a step, it did not
    // re-aim the panel.
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    await expect(page.getByRole('button', { name: /Rename this step \(currently greet\)/ })).toBeVisible();
    await expect(tile(page, 'trigger_1')).toHaveClass(/selected/);
  });

  test('clicking bare canvas leaves the panel', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    await page.waitForTimeout(600); // the open re-frames the canvas; let it land

    const at = await blank(page);
    await page.mouse.click(at.x, at.y);
    /* Gone from the DOM, not merely shut: with nothing selected the side cell
       has no step to show, so the panel unmounts. `not.toHaveAttribute` is the
       wrong assertion for that — Playwright still requires the element to
       exist, so it fails with "element(s) not found" on the very outcome it is
       supposed to accept. */
    await expect(panel(page)).toHaveCount(0);
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);
  });

  test('double-clicking a second step swaps the panel without blinking', async ({ page }) => {
    /* The reason the close waits out the double-click window. The first click of
       this double-click lands on a different step, so an immediate close would
       collapse the drawer for the ~150ms until `onNodeDoubleClick` reopened it —
       a blink on the commonest move there is. */
    await fitAll(page);
    await tile(page, 'greet').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');

    const closed: string[] = [];
    const watch = setInterval(() => {}, 1);
    clearInterval(watch);
    const poll = page.evaluate(() => {
      return new Promise<string[]>((resolve) => {
        const seen: string[] = [];
        const id = setInterval(() => {
          const el = document.querySelector('[data-testid="inspector-panel"]');
          seen.push(el?.getAttribute('data-open') === 'true' ? 'o' : 'c');
        }, 25);
        setTimeout(() => {
          clearInterval(id);
          resolve(seen);
        }, 900);
      });
    });
    await tile(page, 'trigger_1').dblclick();
    closed.push(...(await poll));

    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    expect(closed.join(''), 'the drawer should never have shut on the way').not.toContain('c');
  });

  test('a multi-selection draws no bounding square of its own', async ({ page }) => {
    await fitAll(page);
    /* Through the marquee, which is where React Flow draws the box at all —
       and the gesture the report came from. Select mode gives the left button
       to the marquee (`gesturesFor`). */
    await page.getByTestId('canvas-tool-select').click();
    const box = (await pane(page).boundingBox())!;
    await page.mouse.move(box.x + 12, box.y + 12);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width - 12, box.y + box.height - 12, { steps: 14 });
    await page.mouse.up();

    const rect = page.locator('.react-flow__nodesselection-rect');
    await expect(rect).toHaveCount(1); // still there — it is the group drag handle
    // ...but it paints nothing. The per-node ring is the whole affordance.
    const painted = await rect.evaluate((el) => {
      const style = getComputedStyle(el);
      return { border: style.borderStyle, background: style.backgroundColor };
    });
    expect(painted.border).toBe('none');
    expect(['rgba(0, 0, 0, 0)', 'transparent']).toContain(painted.background);
  });

  test('expanding a sub-workflow pushes the steps after it aside', async ({ page }) => {
    await fitAll(page);
    const before = (await tile(page, 'store').boundingBox())!;
    const loopBefore = (await tile(page, 'each_ticket').boundingBox())!;
    // Collapsed, `store` sits just past the loop's tile.
    expect(before.x).toBeGreaterThan(loopBefore.x);

    await expandLoop(page);
    await fitAll(page);

    const frame = (await tile(page, 'each_ticket').boundingBox())!;
    const after = (await tile(page, 'store').boundingBox())!;
    // The whole point: `store` is clear of the frame rather than under it.
    expect(after.x).toBeGreaterThanOrEqual(frame.x + frame.width - 1);
  });

  test('the frame holds its child’s tiles, names and add-after buttons', async ({ page }) => {
    await expandLoop(page);
    await fitAll(page);

    const frame = (await tile(page, 'each_ticket').boundingBox())!;
    const children = page.locator('.react-flow__node[data-id^="sub:each_ticket:"]');
    for (let i = 0; i < (await children.count()); i += 1) {
      const child = children.nth(i);
      // The tile's whole rendered footprint — the name below it and the `+`
      // beside it included, which is what `TILE_BLEED` sizes the frame for.
      const box = (await child.evaluate((el) => {
        const rect = el.getBoundingClientRect();
        let { left, right, bottom } = rect;
        for (const node of el.querySelectorAll('*')) {
          const r = node.getBoundingClientRect();
          if (r.width === 0 && r.height === 0) continue;
          left = Math.min(left, r.left);
          right = Math.max(right, r.right);
          bottom = Math.max(bottom, r.bottom);
        }
        return { left, right, bottom };
      })) as { left: number; right: number; bottom: number };

      expect(box.left, `child ${i} spills left`).toBeGreaterThanOrEqual(frame.x - 1);
      expect(box.right, `child ${i} spills right`).toBeLessThanOrEqual(frame.x + frame.width + 1);
      expect(box.bottom, `child ${i} spills below`).toBeLessThanOrEqual(frame.y + frame.height + 1);
    }
  });

  test('collapsing puts the layout back, and expanding never dirtied it', async ({ page }) => {
    await fitAll(page);
    const before = (await tile(page, 'store').boundingBox())!;
    const save = page.getByRole('button', { name: /^Save/ });
    /* The baseline, not "clean": the editor already has its own reasons to hold
       a draft on load. What this test owns is that *expanding* adds none. */
    const dirtyBefore = await save.isEnabled();

    await expandLoop(page);
    await tile(page, 'each_ticket').getByRole('button', { name: /collapse/i }).click();
    await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(0);
    await fitAll(page);

    const after = (await tile(page, 'store').boundingBox())!;
    expect(Math.abs(after.x - before.x)).toBeLessThan(2);
    expect(Math.abs(after.y - before.y)).toBeLessThan(2);
    // The reflow is display-only, so looking at a child changes nothing saveable.
    expect(await save.isEnabled()).toBe(dirtyBefore);
  });

  test('clicking a child’s steps moves the selection instead of piling it up', async ({ page }) => {
    await expandLoop(page);
    await fitAll(page);

    const first = page.locator('.react-flow__node[data-id="sub:each_ticket:start"]');
    const second = page.locator('.react-flow__node[data-id="sub:each_ticket:shape_1"]');

    await first.click();
    await expect(first).toHaveClass(/selected/);

    await second.click();
    await expect(second).toHaveClass(/selected/);
    // The reported defect: the first one stayed lit and the selection grew.
    await expect(first).not.toHaveClass(/selected/);

    // And a click on bare canvas lets go of everything.
    const at = await blank(page);
    await page.mouse.click(at.x, at.y);
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);
  });

  test('a shifted node dragged past the frame keeps the position it was dropped at', async ({
    page,
  }) => {
    /* The edge case the reflow's shape is chosen for. `store` is pushed aside by
       the open frame, so what React Flow reports on a drag is `stored + dx`.
       Two things have to hold and neither is visible from a unit test:

       ① The offset is **inverted** before anything is stored. Without that the
          shifted coordinate is written to the definition and the node has really
          moved — invisibly, until the frame collapses.
       ② Membership is **pinned**, so dragging left past the step does not drop
          `store` out of the set mid-gesture. If it did, the node would lurch by
          `dx` under the cursor and land `dx` away from the pointer. */
    await fitAll(page);
    const collapsed = await nodePos(page, 'store');

    await expandLoop(page);
    await fitAll(page);
    /* Measured here rather than straight after the expand: the frame settles its
       size over a couple of frames, and a `dx` read before it does is stale by
       however much it grew afterwards. */
    const expanded = await nodePos(page, 'store');
    const dx = expanded.x - collapsed.x;
    expect(dx, 'the frame should have pushed `store` aside at all').toBeGreaterThan(100);

    /* Left by more than the gap between `store` and the step, so its *stored*
       x lands the far side of `each_ticket`'s — which is the test the membership
       rule applies, and the exact point a live-derived one would flip at. Not
       the frame's drawn left edge, which is much further and would put the
       pointer off screen (Playwright clamps to the viewport, so the drag would
       quietly come up short). */
    const gap = collapsed.x - 520; // `each_ticket`'s stored x, from the fixture
    const travel = gap + 140;
    const zoom = await zoomOf(page);
    const from = (await tile(page, 'store').boundingBox())!;
    const screenDx = -travel * zoom;
    const pane0 = (await pane(page).boundingBox())!;
    expect(from.x + from.width / 2 + screenDx, 'the drag must stay on screen').toBeGreaterThan(
      pane0.x + 10,
    );

    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(from.x + from.width / 2 + screenDx, from.y + from.height / 2, {
      steps: 20,
    });
    await page.mouse.up();
    await page.waitForTimeout(200);

    /* ② It tracked the pointer across the boundary. The tolerance is loose
       because a synthetic drag loses its first step to React Flow's drag
       threshold (~11px here) — but it cannot mask what it is looking for: a
       membership that flipped mid-gesture would show up as a whole `dx`, which
       is 800-odd units, two orders above the slack. */
    const dropped = await nodePos(page, 'store');
    const drift = Math.abs(dropped.x - (expanded.x - travel));
    const detail = `collapsed=${collapsed.x} expanded=${expanded.x} dx=${dx} dropped=${dropped.x}`;
    expect(drift, detail).toBeLessThan(40);
    expect(drift, `a lurch of ~dx is the failure this guards. ${detail}`).toBeLessThan(dx / 4);

    // ① And the stored coordinate had the offset taken back off it. Collapsing
    // drops the shift, so the gap between drawn and stored shows up here.
    await tile(page, 'each_ticket').getByRole('button', { name: /collapse/i }).click();
    await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(0);
    await page.waitForTimeout(200);

    const stored = await nodePos(page, 'store');
    expect(Math.abs(stored.x - (dropped.x - dx))).toBeLessThan(6);
    // Which is also to say: it kept the move the user made, and only the move.
    expect(Math.abs(stored.x - (collapsed.x - travel))).toBeLessThan(40);
    // And it really did end up the far side of the step it started to the right
    // of — the crossing this test exists for actually happened.
    expect(stored.x).toBeLessThan(520);
  });

  test('the pencil is a bubble on the tile’s outer top-left corner', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').click(); // selection reveals it; hover would too

    const box = (await tile(page, 'greet').boundingBox())!;
    const pencil = (await tile(page, 'greet').getByTestId('node-edit').boundingBox())!;
    // Outside the tile on both axes — a corner bubble, not a badge inside it.
    expect(pencil.x).toBeLessThan(box.x);
    expect(pencil.y).toBeLessThan(box.y);
    // And it still opens the panel from there.
    await tile(page, 'greet').getByTestId('node-edit').click();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
  });

  test('an expanded frame names the step type that wraps it', async ({ page }) => {
    /* An expanded Loop and an expanded Sub-workflow used to be identical: the
       header named the child flow and nothing named the parent. One runs its
       child once, the other once per item, and that decides how everything
       inside is read. */
    await expandLoop(page);
    // The step's own type, named on the frame: `each_ticket` is a Loop.
    const marker = page.getByTestId('subflow-group').getByTitle(/loop/i).first();
    await expect(marker).toBeVisible();
    await expect(marker.locator('svg, img')).toHaveCount(1);
  });

  test('a collapsed child-flow step reads as a container', async ({ page }) => {
    await fitAll(page);
    const stack = tile(page, 'each_ticket').getByTestId('child-flow-stack');
    await expect(stack).toBeVisible();
    // Legible against the dot grid, not the near-invisible 0.3/0.15 it was.
    const opacities = await stack.evaluate((el) =>
      [...el.children].map((c) => Number(getComputedStyle(c as HTMLElement).opacity)),
    );
    expect(Math.max(...opacities)).toBeGreaterThanOrEqual(0.5);
    // And the pill says what it opens, not just that it opens.
    await expect(tile(page, 'each_ticket').getByTestId('subflow-expand')).toBeVisible();
  });

  test('the frame leaves room above the first row and below the last label', async ({ page }) => {
    await expandLoop(page);
    await fitAll(page);
    const frame = (await tile(page, 'each_ticket').boundingBox())!;
    const header = (await page.locator('.tamtree-subflow-header').first().boundingBox())!;
    const child = (await page
      .locator('.react-flow__node[data-id^="sub:each_ticket:"]')
      .first()
      .boundingBox())!;
    // Clear of the header's bottom rule rather than flush against it.
    expect(child.y - (header.y + header.height)).toBeGreaterThan(4);
    expect(frame.y + frame.height - (child.y + child.height)).toBeGreaterThan(20);
  });

  test('the pencil on a step inside a frame opens that step’s panel', async ({ page }) => {
    /* `openNodePanel` refused every `sub:` id — "its own panel arrives with the
       multi-document work". That work landed in phases 5 and 6, and the refusal
       outlived it: the pencil and the double-click did nothing at all on every
       step inside an open frame. */
    await expandLoop(page);
    await fitAll(page);
    const child = page.locator('.react-flow__node[data-id="sub:each_ticket:shape_1"]');
    /* Zoom in first: a whole flow plus an open frame fits at ~0.58, and below
       `LABEL_COLLAPSE_ZOOM` (0.6) a tile drops its entire label row — the pencil
       with it. That is correct behaviour, not the bug under test.

       **Nothing is selected before the pencil is pressed**, and that is the
       whole point. An earlier version of this test clicked the child first and
       passed against a broken build: the pencil was handing over the child's
       *bare* id, which the canvas cannot resolve, so the panel simply reopened
       on the step the click had already selected. Hover reveals the pencil
       without selecting anything, so only the pencil can be responsible. */
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await page.waitForTimeout(400);
    await child.scrollIntoViewIfNeeded();
    await child.hover();
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);

    await child.getByTestId('node-edit').click();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    await expect(child).toHaveClass(/selected/);
  });

  test('the pencil moves the selection across the frame boundary, both ways', async ({ page }) => {
    /* This canvas keeps selection in two places — React Flow's own flag on a
       real node, and `selectedIds` for a step projected into a frame — and the
       pencil goes around the batch that normally keeps them in step. So each
       opener was clearing only its own side, and the step you came *from* went
       on drawing itself selected next to the one you opened. Both directions,
       because they failed for two different reasons. */
    await expandLoop(page);
    await fitAll(page);
    /* One zoom step, to clear `LABEL_COLLAPSE_ZOOM` so the pencil is rendered at
       all — and `trigger_1` rather than `greet`, because it sits at the far left
       where neither the composer dock nor the step panel can cover it. Two zoom
       steps put `greet` under the dock and the hover never landed. */
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await page.waitForTimeout(400);

    const parent = tile(page, 'trigger_1');
    const child = page.locator('.react-flow__node[data-id="sub:each_ticket:shape_1"]');

    // parent → child. A plain click is enough to get the parent selected; what
    // is under test is whether the *child's* pencil then releases it.
    await parent.click();
    await expect(parent).toHaveClass(/selected/);

    await child.scrollIntoViewIfNeeded();
    await child.hover();
    await child.getByTestId('node-edit').click();
    await expect(child).toHaveClass(/selected/);
    await expect(parent).not.toHaveClass(/selected/);
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(1);

    /* child → parent. Opening the child's panel re-framed the viewport onto the
       child (that is the Focus parity, working), which puts the leftmost step
       off screen — and `scrollIntoViewIfNeeded` cannot help, because React Flow
       moves its canvas with a transform and there is nothing to scroll. So the
       canvas is panned back by hand: a left-drag on blank pane, which is what
       hand mode binds it to. */
    await fitAll(page);
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await page.waitForTimeout(400);
    const box = (await pane(page).boundingBox())!;
    const grabY = box.y + box.height - 80;
    await page.mouse.move(box.x + 200, grabY);
    await page.mouse.down();
    await page.mouse.move(box.x + 760, grabY, { steps: 12 });
    await page.mouse.up();
    await page.waitForTimeout(200);

    await parent.hover();
    await parent.getByTestId('node-edit').click();
    await expect(parent).toHaveClass(/selected/);
    await expect(child).not.toHaveClass(/selected/);
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(1);
  });

  test('opening a panel centres the step, even one the reflow moved', async ({ page }) => {
    /* The framing read `nodes` — the *saved* layout — so with a frame open it
       centred a point a few hundred pixels from the step it had just opened on.
       It reads React Flow's store now, which is where the Focus control reads. */
    await expandLoop(page);
    await fitAll(page);
    await tile(page, 'store').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
    await page.waitForTimeout(500);

    const afterOpen = (await tile(page, 'store').boundingBox())!;

    /* The comparison the request actually names: press Focus on that same step
       and the viewport must not move. The two used to frame differently — the
       panel fitted into the column left beside the drawer, Focus into the whole
       canvas — so opening a step and centring it landed in two places. */
    await page.getByRole('button', { name: 'Focus' }).click();
    await page.waitForTimeout(500);
    const afterFocus = (await tile(page, 'store').boundingBox())!;

    expect(Math.abs(afterOpen.x - afterFocus.x)).toBeLessThan(4);
    expect(Math.abs(afterOpen.y - afterFocus.y)).toBeLessThan(4);
  });

  test('the frame header wears the step’s own colour', async ({ page }) => {
    await expandLoop(page);
    const header = page.locator('.tamtree-subflow-header').first();
    const bg = await header.evaluate((el) => getComputedStyle(el).backgroundColor);
    const surface = await page.evaluate(
      () => getComputedStyle(document.body).getPropertyValue('--surface').trim(),
    );
    // Not the plain surface it used to be — a wash of the node's hue.
    expect(bg).not.toBe(surface);
    expect(bg).not.toBe('rgba(0, 0, 0, 0)');
  });

  test('expanding animates rather than cutting', async ({ page }) => {
    await fitAll(page);
    const wrapper = page.locator('[data-tool]').first();
    await expect(wrapper).not.toHaveAttribute('data-settling', 'true');

    // Catch the window while it is open: it is held only for the motion.
    const settling = page.waitForFunction(
      () => document.querySelector('[data-tool]')?.getAttribute('data-settling') === 'true',
      undefined,
      { timeout: 3000 },
    );
    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await settling;

    // And released again, so a drag afterwards is not dragging through 350ms of
    // transition.
    await expect(wrapper).not.toHaveAttribute('data-settling', 'true', { timeout: 3000 });
  });

  test('collapsing shrinks the frame before it unmounts it', async ({ page }) => {
    /* Collapsing landed harder than expanding, and easing could not have fixed
       it: the step left `expandedSteps` in one frame, so React Flow re-typed it
       to a tile, dropped its size and unmounted every child at once — and an
       unmount is the one thing no transition carries. Only the neighbours
       sliding back was animated. */
    await expandLoop(page);
    await fitAll(page);
    const open = (await tile(page, 'each_ticket').boundingBox())!;
    expect(open.width).toBeGreaterThan(200);

    /* Armed before the click, not sampled after it: the whole closing window is
       ~280ms, and a fixed wait plus a couple of round trips lands outside it as
       often as in. */
    const shrinking = page.waitForFunction(
      (was: number) => {
        const wrapper = document.querySelector('[data-tool]');
        const frame = document.querySelector('.react-flow__node[data-id="each_ticket"]');
        const children = document.querySelectorAll('[data-id^="sub:each_ticket:"]').length;
        if (!wrapper || !frame) return false;
        // Still a frame, holding its children, and already on its way down.
        return (
          wrapper.getAttribute('data-closing') === 'true' &&
          children > 0 &&
          frame.getBoundingClientRect().width < was
        );
      },
      open.width,
      { timeout: 3000 },
    );
    await tile(page, 'each_ticket').getByRole('button', { name: /collapse/i }).click();
    await shrinking;

    // And it finishes: children gone, the closing flag released.
    await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(0);
    await expect(page.locator('[data-tool][data-closing]')).toHaveCount(0);
  });

  test('hand and select ride the zoom bar, and edit mode is gone', async ({ page }) => {
    await expect(page.getByTestId('canvas-tool-hand')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('canvas-tool-select')).toBeVisible();
    await expect(page.getByTestId('canvas-tool-edit')).toHaveCount(0);

    // In the same cluster as Fit and Focus, not a floating strip of their own.
    const bar = page.getByRole('button', { name: 'Fit' }).locator('xpath=..');
    await expect(bar.getByTestId('canvas-tool-hand')).toHaveCount(1);

    await page.getByTestId('canvas-tool-select').click();
    await expect(page.locator('[data-tool="select"]')).toHaveCount(1);
  });
});
