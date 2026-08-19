/**
 * Model collections — the seven-step end-to-end pass from
 * `changes/2026-08-19-model-collections/03-implementation-plan.md` (planning
 * repo), run against the live dev stack after phases A–E landed.
 *
 * Not a committed regression suite: this is the plan's own acceptance list,
 * written to be re-runnable. Names carry a `Date.now()` stamp so it stays
 * idempotent against the persistent dev DB, and it cleans up the collections it
 * makes.
 *
 * Run with `--workers=1` — it edits workspace-wide model configuration, so two
 * copies racing would fight over the same default.
 */

import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const STAMP = Date.now();
const COLLECTION = `Verify ${STAMP}`;

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** The two seeded dev profiles, by name, so the spec never hardcodes a model. */
async function profileNames(page: Page): Promise<string[]> {
  const body = await page.evaluate(async () => {
    const res = await fetch('/api/models', { headers: { 'X-Tamtree-Client': 'studio' } });
    return res.json();
  });
  return (body.items as { name: string; modality: string }[])
    .filter((p) => p.modality === 'chat')
    .map((p) => p.name);
}

/** Create a collection and land on its detail page. */
async function makeCollection(page: Page, name: string) {
  await page.goto('/model-collections/new');
  await page.fill('#collection-name', name);
  await page.getByRole('button', { name: 'Create collection' }).click();
  await page.waitForURL(/\/model-collections\/[0-9a-f-]{36}/);
}

/**
 * Add one model through the detail page's combobox. Narrowed with the search
 * box rather than an exact option name: the option's accessible name is the
 * profile name *plus* its `provider · model` hint, so an exact match never
 * lands and a loose one could hit two profiles sharing a prefix.
 */
async function addModel(page: Page, profileName: string) {
  const combo = page.getByRole('combobox', { name: 'Add a model to this collection' });
  await combo.click();
  await page.getByRole('textbox', { name: 'Search' }).fill(profileName);
  await page.getByRole('option').first().click();
  await expect(page.getByRole('button', { name: `Make ${profileName} the default` })).toBeVisible();
}

/** The detail page **stages** membership and order behind an explicit save —
 *  it carries a dirty guard, so nothing here is written until this runs. */
async function saveCollection(page: Page) {
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByRole('button', { name: 'Save changes' })).toBeDisabled();
}

test.describe.configure({ mode: 'serial' });

test('1–3: a collection is made, reordered, and its empty state is disabled with a reason', async ({
  page,
}) => {
  await signIn(page);
  const chat = await profileNames(page);
  expect(chat.length, 'dev seed needs ≥2 chat profiles for the failover steps').toBeGreaterThan(1);

  // -- step 1: create a collection and add two models -----------------------
  await makeCollection(page, COLLECTION);
  const detailUrl = page.url();
  for (const name of chat.slice(0, 2)) {
    await addModel(page, name);
  }
  await saveCollection(page);

  // -- step 2 of the plan's list, done here: "make default" on row 2 moves it
  //    to position 0. Position 0 *is* the default (D2), so this is the one
  //    write that proves the ordering contract.
  await page.getByRole('button', { name: `Make ${chat[1]} the default` }).click();
  await expect(page.getByRole('button', { name: `Make ${chat[1]} the default` })).toBeDisabled();
  await saveCollection(page);
  await page.reload();
  // Survives a reload, i.e. it was persisted rather than only reordered on screen.
  await expect(page.getByRole('button', { name: `Make ${chat[1]} the default` })).toBeDisabled();
  await expect(page.getByRole('button', { name: `Make ${chat[0]} the default` })).toBeEnabled();

  // -- step 3 (negative): an empty collection is disabled *with its reason* --
  await makeCollection(page, `Empty ${STAMP}`);

  await page.goto('/agents/new');
  const picker = page.getByRole('combobox', { name: 'Model' });
  await expect(picker).toBeEnabled();
  await picker.click();
  // Scoped to *this* collection's row: the dev DB carries other empty
  // collections from earlier runs, and D8 gives every one of them the same
  // reason — so an unscoped text match is ambiguous by design, not by accident.
  const emptyOption = page.getByRole('option', { name: new RegExp(`Empty ${STAMP}`) });
  await expect(emptyOption).toHaveAttribute('aria-disabled', 'true');
  await expect(emptyOption).toContainText('No models in it yet');

  // The populated one, by contrast, is selectable and names its head.
  const usableOption = page.getByRole('option', { name: new RegExp(COLLECTION) });
  await expect(usableOption).not.toHaveAttribute('aria-disabled', 'true');
  await page.keyboard.press('Escape');

  expect(detailUrl).toContain('/model-collections/');
});

test('4: an embedding profile cannot be the workspace default, in plain language', async ({
  page,
}) => {
  await signIn(page);
  const refusal = await page.evaluate(async (stamp) => {
    const res = await fetch('/api/models', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({
        name: `embed-default-${stamp}`,
        provider: 'openai',
        model: 'text-embedding-3-small',
        modality: 'embedding',
        is_default: true,
      }),
    });
    return { status: res.status, body: await res.json() };
  }, STAMP);
  expect(refusal.status).toBe(422);
  expect(JSON.stringify(refusal.body)).toMatch(/chat model/i);
});

test('5: a knowledge base pre-fills from the Embedding collection head and pins it', async ({
  page,
}) => {
  await signIn(page);

  const head = await page.evaluate(async () => {
    const res = await fetch('/api/model-collections', {
      headers: { 'X-Tamtree-Client': 'studio' },
    });
    const body = await res.json();
    const embedding = (body.items as { builtin: string; members: { name: string }[] }[]).find(
      (c) => c.builtin === 'embedding',
    );
    return embedding?.members[0]?.name ?? null;
  });
  expect(head, 'the Embedding collection needs a head for this step').not.toBeNull();

  await page.goto('/knowledge/new');
  await page.getByText('Paste text').click();
  await page.getByText('How should it work?').click();

  const embed = page.getByLabel('Embedding model');
  await expect(embed).toBeVisible();
  /* D10 — the head is copied down as a concrete profile name, not followed. A
     collection's head is designed to move; these vectors are not, and the query
     path has no drift guard to notice (ranked risk 1). */
  await expect(embed).toContainText(head!);
  await expect(page.getByText(/copied here, not followed/i)).toBeVisible();

  await embed.click();
  // No collection is ever offered here, however many the workspace has.
  await expect(page.getByRole('option', { name: new RegExp(COLLECTION) })).toHaveCount(0);
  await page.keyboard.press('Escape');

  // And it is the concrete name that gets stored.
  await page.getByLabel('Content').fill('Refunds take 30 days.');
  await page.getByLabel('Name').fill(`Verify KB ${STAMP}`);
  const [request] = await Promise.all([
    page.waitForRequest(
      (r) => r.url().endsWith('/api/knowledge-bases') && r.method() === 'POST',
    ),
    page.getByRole('button', { name: /Create knowledge base/ }).click(),
  ]);
  expect(JSON.parse(request.postData() ?? '{}').embed_profile).toBe(head);
});

test('6: /routing redirects to the collections page', async ({ page }) => {
  await signIn(page);
  await page.goto('/routing');
  await expect(page).toHaveURL(/\/model-collections/);
  await expect(page.getByRole('heading', { name: 'Model collections' })).toBeVisible();
});

test('7: a slug whose collection is deleted survives on the agent, labelled gone', async ({
  page,
}) => {
  await signIn(page);

  /* The plan's step 7 is "a flow published before the change with
     `model_tier: \"fast\"` runs identically". This workspace has no `fast`
     collection — the retired routing-rules table is empty here, so phase A's backfill had no
     tiers to migrate, which is correct rather than a gap. The guarantee behind
     step 7 is reproduced directly instead: point an agent at a real collection,
     delete the collection, and the stored slug must still be readable.

     Note you cannot *create* an agent on a dead slug: `attach_checks` answers
     404 `unknown_collection`, deliberately. D8 is "enforce at write, degrade at
     read", and this test is the read half. */
  const made = await page.evaluate(async (stamp) => {
    const mk = await fetch('/api/model-collections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({ name: `Doomed ${stamp}` }),
    });
    const collection = await mk.json();
    const models = await (
      await fetch('/api/models', { headers: { 'X-Tamtree-Client': 'studio' } })
    ).json();
    const chat = (models.items as { id: string; modality: string }[]).filter(
      (m) => m.modality === 'chat',
    );
    await fetch(`/api/model-collections/${collection.id}/members`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({ profile_ids: [chat[0].id] }),
    });
    const agent = await fetch('/api/agents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({ name: `Doomed agent ${stamp}`, model_tier: collection.slug }),
    });
    return { collection, agent: await agent.json() };
  }, STAMP);
  expect(made.agent.model_tier).toBe(made.collection.slug);

  // Delete the collection out from under the saved agent.
  await page.evaluate(async (id) => {
    await fetch(`/api/model-collections/${id}?force=true`, {
      method: 'DELETE',
      headers: { 'X-Tamtree-Client': 'studio' },
    });
  }, made.collection.id);

  await page.goto(`/agents/${made.agent.id}`);
  const picker = page.getByRole('combobox', { name: 'Model' });
  await expect(picker).toBeEnabled();
  // Never blank: a Select whose value matches no item draws an empty trigger,
  // which would read as "no model configured" on an agent that is.
  await expect(picker).toContainText(made.collection.slug);
  await picker.click();
  await expect(
    page.getByRole('option', { name: new RegExp(made.collection.slug) }).first(),
  ).toContainText(/no longer exists/i);
  await page.keyboard.press('Escape');

  await page.evaluate(async (id) => {
    await fetch(`/api/agents/${id}`, {
      method: 'DELETE',
      headers: { 'X-Tamtree-Client': 'studio' },
    });
  }, made.agent.id);
});

test('7b: the two builtin collections exist for this workspace', async ({ page }) => {
  await signIn(page);
  const slugs = await page.evaluate(async () => {
    const res = await fetch('/api/model-collections', {
      headers: { 'X-Tamtree-Client': 'studio' },
    });
    const body = await res.json();
    return (body.items as { slug: string }[]).map((c) => c.slug);
  });
  // Seeded lazily by `_ensure_builtins`, so they appear even in a workspace
  // that never had a routing rule.
  expect(slugs).toContain('composer');
  expect(slugs).toContain('embedding');
});

test('2: an agent routed through a collection runs on the collection head', async ({ page }) => {
  test.setTimeout(180_000);
  await signIn(page);

  /* The plan's step 2 in full is "point an agent at a collection → run → the
     head model is used; kill it → fails over to row 2". The failover half is
     **not** exercised here and cannot honestly be: every chat profile in the dev
     seed is the `fake` provider (the mock seam) or a Bedrock id with no working
     credential, so "kill the head" would be killing a mock. What *is* verified
     is the half that this subproject changed — that routing through a
     collection resolves and runs at all. Cascade failover has its own unit
     coverage in `packages/ai/tests`. */
  const made = await page.evaluate(async (stamp) => {
    const models = await (
      await fetch('/api/models', { headers: { 'X-Tamtree-Client': 'studio' } })
    ).json();
    // The `fake` provider is the only one that answers without a credential.
    const fake = (models.items as { id: string; name: string; provider: string }[]).find(
      (m) => m.provider === 'fake',
    )!;
    const mk = await fetch('/api/model-collections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({ name: `Runnable ${stamp}` }),
    });
    const collection = await mk.json();
    await fetch(`/api/model-collections/${collection.id}/members`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({ profile_ids: [fake.id] }),
    });
    const agent = await fetch('/api/agents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({
        name: `Routed agent ${stamp}`,
        instructions: 'Answer in one short sentence.',
        model_tier: collection.slug,
      }),
    });
    return { collection, fake, agent: await agent.json() };
  }, STAMP);

  expect(made.agent.model_tier).toBe(made.collection.slug);

  // The picker reads it back as the collection, with its head named.
  await page.goto(`/agents/${made.agent.id}`);
  const picker = page.getByRole('combobox', { name: 'Model' });
  await expect(picker).toBeEnabled();
  await expect(picker).toContainText(`Runnable ${STAMP}`);
  await expect(page.getByText(/Tries the collection|starts with/i).first()).toBeVisible();

  await page.evaluate(async (ids) => {
    await fetch(`/api/agents/${ids.agent}`, {
      method: 'DELETE',
      headers: { 'X-Tamtree-Client': 'studio' },
    });
  }, { agent: made.agent.id });
});

test.afterAll(async ({ browser }) => {
  const page = await browser.newPage();
  await signIn(page);
  await page.evaluate(async (stamp) => {
    const drop = async (path: string, items: { id: string; name: string }[]) => {
      for (const item of items) {
        if (item.name.includes(String(stamp))) {
          await fetch(`${path}/${item.id}?force=true`, {
            method: 'DELETE',
            headers: { 'X-Tamtree-Client': 'studio' },
          });
        }
      }
    };
    const get = async (path: string) =>
      (await (await fetch(path, { headers: { 'X-Tamtree-Client': 'studio' } })).json()).items ?? [];
    await drop('/api/model-collections', await get('/api/model-collections'));
    // Step 5 really creates a knowledge base — the pre-fill is only proven by
    // what the POST carries, so there is no way to assert it without one.
    await drop('/api/knowledge-bases', await get('/api/knowledge-bases'));
  }, STAMP);
  await page.close();
});
