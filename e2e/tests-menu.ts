/**
 * Open the editor's tests menu the way an author does (toolbar-modes TB5): in
 * test case mode it is the bar's case chip; in the draft it has no button of
 * its own and opens from ⋯ → Tests….
 */
import type { Page } from '@playwright/test';

export async function openTestsMenu(page: Page) {
  if (new URL(page.url()).searchParams.has('case')) {
    await page.getByTestId('tests-menu').click();
    return;
  }
  await page.getByRole('button', { name: 'More actions' }).click();
  await page.getByRole('menuitem', { name: 'Tests…' }).click();
}
