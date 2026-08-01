/**
 * The instructions editor end to end (task 2.2, D-AI1/D-AI2).
 *
 * The component suite covers the round-trip law and the toggle, but it runs in
 * jsdom, which lays out no contenteditable and runs none of ProseMirror's real
 * input handling — the markdown input rules (`## `, `- `) are keystroke-driven
 * and simply cannot fire there. So the claim this task actually makes — *styled
 * content survives a save and a reload* — is only testable here.
 *
 * Nothing below assumes what the agent's instructions currently are: each test
 * writes a known string through the raw editor first. The dev workspace is
 * shared with the other agent specs and its first agent has been edited by
 * whichever of them ran last.
 *
 * Needs the dev stack. Run with `--workers=1`, like the other agent specs.
 */

import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

const field = (page: Page) => page.getByRole('textbox', { name: 'Instructions' });
const toggle = (page: Page) => page.getByRole('button', { name: 'Raw markdown' });
const saveBar = (page: Page) => page.getByRole('region', { name: 'Unsaved changes' });

/** Whichever editor is showing, get to the one asked for. The field opens in
 *  raw mode whenever the stored markdown is lossy, so neither is a safe
 *  assumption at the start of a test. */
async function useRaw(page: Page, raw: boolean) {
  await expect(toggle(page)).toBeVisible();
  if ((await toggle(page).getAttribute('aria-pressed')) !== String(raw)) {
    await toggle(page).click();
  }
  await expect(toggle(page)).toHaveAttribute('aria-pressed', String(raw));
}

/** The exact stored string, read the way a user can read it. */
async function rawMarkdown(page: Page): Promise<string> {
  await useRaw(page, true);
  return field(page).inputValue();
}

/** Put the agent in a known state and persist it. */
async function setInstructions(page: Page, markdown: string) {
  await useRaw(page, true);
  await field(page).fill(markdown);
  await save(page);
}

async function save(page: Page) {
  // Task 5.6 (D-AI10) dropped the version chrome from the save bar -- it's a
  // plain "Save" now, not "Save & publish vN".
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(saveBar(page)).toBeHidden();
}

async function openFirstAgent(page: Page) {
  await page.goto('/agents');
  await page.getByRole('cell', { name: /./ }).first().click();
  await page.waitForURL('**/agents/*');
  await expect(field(page)).toBeVisible();
}

test('styled content survives a save and a reload, as markdown', async ({ page }) => {
  await signIn(page);
  await openFirstAgent(page);
  await setInstructions(page, 'Answer customer questions.');
  await useRaw(page, false);

  // Type the way a user does: the markdown input rules turn these into a real
  // heading and a real list as the characters land.
  await field(page).click();
  await page.keyboard.press('End'); // clicked into the only paragraph; go to its end
  await page.keyboard.press('Enter');
  await page.keyboard.type('## Refunds');
  await page.keyboard.press('Enter');
  await page.keyboard.type('- check the order first');
  await page.keyboard.press('Enter');
  await page.keyboard.type('never promise a date');

  // It is rich content, not text that looks like markdown.
  await expect(field(page).getByRole('heading', { name: 'Refunds' })).toBeVisible();
  await expect(field(page).locator('ul li')).toHaveCount(2);

  const beforeSave = await rawMarkdown(page);
  expect(beforeSave).toContain('## Refunds');
  expect(beforeSave).toContain('- check the order first');
  expect(beforeSave).toContain('- never promise a date');
  // IA1: what leaves the page is a markdown string, not HTML.
  expect(beforeSave).not.toContain('<p>');
  expect(beforeSave).not.toContain('<h2>');

  await save(page);
  await page.reload();
  await expect(field(page)).toBeVisible();

  // The point of the task: the same markdown came back, and it came back in the
  // WYSIWYG — the guard did not have to fall back to raw mode.
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false');
  await expect(field(page).getByRole('heading', { name: 'Refunds' })).toBeVisible();
  expect(await rawMarkdown(page)).toBe(beforeSave);
});

test('opening a saved agent changes nothing until the user edits it (IA2)', async ({ page }) => {
  await signIn(page);
  await openFirstAgent(page);
  await setInstructions(page, '## Refunds\n\n- check the order first\n- never promise a date');

  await page.reload();
  await expect(field(page)).toBeVisible();
  // Merely opening the page must not dirty it — a WYSIWYG quietly rewriting
  // stored instructions is the failure the round-trip law exists to prevent.
  await expect(saveBar(page)).toBeHidden();
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false');
  expect(await rawMarkdown(page)).toBe(
    '## Refunds\n\n- check the order first\n- never promise a date',
  );
  await expect(saveBar(page)).toBeHidden();
});

test('markdown the visual editor would change opens raw, and converts only on request', async ({
  page,
}) => {
  await signIn(page);
  await openFirstAgent(page);
  // `_italic_` is valid markdown that TipTap re-emits as `*italic*` — lossy by
  // the letter of the law, so the change must be offered, never applied.
  await setInstructions(page, 'Be _brief_ and kind.');
  await page.reload();
  await expect(field(page)).toBeVisible();

  const notice = page.getByText('This text uses formatting the visual editor would change');
  await expect(notice).toBeVisible();
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'true');
  await expect(saveBar(page)).toBeHidden(); // untouched on the way in
  expect(await field(page).inputValue()).toBe('Be _brief_ and kind.');

  await page.getByRole('button', { name: 'Convert' }).click();
  await expect(notice).toBeHidden();
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false');
  // An explicit edit: the save bar appears, so the user can still back out.
  await expect(saveBar(page)).toBeVisible();
  expect(await rawMarkdown(page)).toBe('Be *brief* and kind.');
});

test('typing into the middle of the raw editor does not move the caret', async ({ page }) => {
  // A controlled textarea that re-renders through the form's state on every
  // keystroke is exactly where caret jumps show up, and nothing in jsdom would
  // catch one. The selection is set directly rather than with keyboard
  // navigation: the "go to start" chord differs per platform, and a no-op one
  // would leave the caret at the end and quietly pass this test.
  await signIn(page);
  await openFirstAgent(page);
  await setInstructions(page, 'Answer questions. Escalate when unsure.');

  await useRaw(page, true);
  await field(page).evaluate((element) => {
    const textarea = element as HTMLTextAreaElement;
    textarea.focus();
    textarea.setSelectionRange('Answer '.length, 'Answer '.length);
  });
  await page.keyboard.type('all ');

  expect(await field(page).inputValue()).toBe('Answer all questions. Escalate when unsure.');
  // And the caret is still where the typing left it, not at the end.
  expect(await field(page).evaluate((el) => (el as HTMLTextAreaElement).selectionStart)).toBe(
    'Answer all '.length,
  );
});
