/**
 * Run the draft the way an author now does (resume-plan R9): the toolbar's
 * `Run draft…` only opens the run panel, and the panel's own button runs. The
 * panel is then closed — the run carries on — so a spec written against the
 * one-click toolbar Run finds the editor as it left it.
 */
import { expect, type Page } from '@playwright/test';

/** The toolbar's Run, which opens the run panel. */
export function runDraftButton(page: Page) {
  return page.getByRole('button', { name: 'Run draft…', exact: true });
}

export async function runDraft(page: Page) {
  await runDraftButton(page).click();
  const panel = page.getByTestId('run-plan-panel');
  await expect(panel).toBeVisible();
  await page.getByTestId('run-plan-run').click();
  await page.getByRole('button', { name: 'Close the run plan' }).click();
  await expect(panel).toHaveCount(0);
}
