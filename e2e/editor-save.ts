/**
 * Save the open flow the way an author now does: ⌘S. The editor autosaves, so
 * its bar has no Save button (only a code-managed flow or unsaved child
 * workflows grow one) — the save slot's receipt is what says it landed.
 */
import { expect, type Page } from '@playwright/test';

export async function saveFlow(page: Page) {
  await page.keyboard.press('ControlOrMeta+s');
  await expect(page.getByTestId('save-status')).toHaveAttribute('data-state', 'saved');
}
