/**
 * The two page benchmarks, as a test that fails when the old shape comes back.
 *
 * `/foundations/list` and `/foundations/form` say what a listing and a detail
 * page are, and the two skills write that down. Nothing enforced it. That is
 * not a hypothetical: the token migration reached zero deep imports, zero
 * arbitrary radii and one hand-rolled table, and then **two separate merges in
 * two days** arrived carrying `px-4.5`, `text-[13.5px]` and eleven deep imports
 * — branches cut before the migration and merged after it, by authors doing
 * nothing wrong. A design system does not hold because a codemod ran once. It
 * holds because something fails when the old shape returns.
 *
 * **This is that something, and it is deliberately the only one.** There is no
 * eslint rule to add alongside it: `eslint.config.js` is three lines of
 * tseslint-recommended, no plugin expresses "don't hand-roll a toolbar", and
 * writing one is a project. A source-assertion test costs nothing in a suite
 * that already runs, and has two precedents in this tree — `editor/tokens.test.ts`
 * reads CSS as text, `foundations/foundations-dev-only.test.ts` greps the built
 * bundle. Do not add a second mechanism.
 *
 * ## How the allowlist works, and why there are two assertions
 *
 * Every rule below is already violated somewhere — this landed at the start of
 * the retrofit, not the end. `ALLOW` names the files that were already
 * offending when the guard went in, so the guard can be strict about everything
 * else from day one.
 *
 * The second assertion is the design. It fails when an allowlisted file is
 * *clean*, which means finishing a page forces the same commit to delete its
 * allowlist line. "Delete what you replace", expressed as a test. Without it,
 * entries rot and the list stops meaning anything, which is how a list of known
 * exceptions becomes a list of exceptions nobody has read.
 *
 * So: **the allowlist only ever shrinks.** A wave's definition of done is N
 * fewer lines in it. Two entries are permanent and say so in place.
 *
 * Two kinds of rule live here. The **textual** ones match a token anywhere in
 * the scanned tree and carry the seeded allowlist. The **structural** ones are
 * scoped to a named list of pages and express a shape rather than a token —
 * they land with the wave that makes them true, so each goes in with an
 * **empty** allowlist. A rule that starts out allowed everywhere teaches
 * nothing.
 *
 * `listing-shell-header` is the first, and it is the wave it came from: every
 * listing renders its own `PageHeader` and none calls `usePageHeader`. It has
 * a second enforcement behind it that costs nothing — `PageHeaderState` no
 * longer has an `action` field at all, so the shell bar cannot hold a page's
 * primary even if someone wants it to.
 *
 * `components/ui/` is never scanned. The primitives are where the raw markup is
 * supposed to live — that is the whole point of IA9, and a rule that forbade it
 * there would forbid the library existing.
 */

import { readFileSync } from 'node:fs';
import { globSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

/**
 * A raw element or class the primitives already cover.
 *
 * `raw-table` deliberately does not name `thead`, `tbody` or `tr`: `Table`
 * composes with those, and the benchmark writes them itself. A hand-rolled
 * `<table>`, `<th>` or `<td>` is the violation.
 *
 * `field-class` matches the **identifier**, not a class string, so
 * `` `${fieldClass} w-auto` `` cannot evade it by interpolation.
 */
const RULES: Record<string, RegExp> = {
  'raw-table': /<(?:table|th|td)[\s>]/,
  'bare-label': /<label[\s>]/,
  'raw-textarea': /<textarea[\s>]/,
  'raw-input': /<input[\s>]/,
  'field-class': /\bfieldClass\b/,
  'arbitrary-type': /\btext-\[[^\]]+\]/,
  'arbitrary-radius': /\brounded-\[[^\]]+\]/,
  'raw-hex': /#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b/,
  'tailwind-palette':
    /\b(?:text|bg|border|ring|fill|stroke|from|to|via)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}\b/,
  'deep-ui-import': /from '(?:\.\.?\/)+components\/ui\/[a-z-]+'/,
  'deprecated-grid': /\bDETAIL_GRID_COLUMNS\b/,
  'private-frame': /^const DETAIL_[A-Z_]+\s*=/m,
  'inline-grid-cols': /gridTemplateColumns/,
  'loading-text': />\s*Loading[….]/,
};

/**
 * Every page the `/foundations/list` benchmark governs, by route.
 *
 * Named rather than globbed: `src/pages/*.tsx` also holds detail pages, drawers
 * and section components, and a rule that cannot tell a listing from a drawer
 * either fires on the drawer or is written so loosely it fires on nothing. A
 * new listing is one line here, and a listing missing from this list is the one
 * failure mode — which the "names a file that is not scanned" assertion below
 * catches when a page is renamed, not when one is forgotten.
 *
 * `TrustPage` is a hub, not a collection — no records, no filter axis. It is in
 * this list because the header rule applies to it identically: its title and
 * its "Add a rule" primary belong to the page, not to the app chrome.
 */
const LISTING_PAGES = [
  'src/pages/AgentsPage.tsx',
  'src/pages/AssetsPage.tsx',
  'src/pages/BudgetsPage.tsx',
  'src/pages/CredentialsPage.tsx',
  'src/pages/EvalsPage.tsx',
  'src/pages/ExtensionsPage.tsx',
  'src/pages/FeedbackPage.tsx',
  'src/pages/FlowsPage.tsx',
  'src/pages/KnowledgePage.tsx',
  'src/pages/MemoriesPage.tsx',
  'src/pages/ModelsPage.tsx',
  'src/pages/ObservabilityPage.tsx',
  'src/pages/PersonasPage.tsx',
  'src/pages/ProposalsPage.tsx',
  'src/pages/RoutingPage.tsx',
  'src/pages/RunsPage.tsx',
  'src/pages/SkillsPage.tsx',
  'src/pages/TemplatesPage.tsx',
  'src/pages/ToolsPage.tsx',
  'src/pages/TrustPage.tsx',
  'src/pages/WidgetsPage.tsx',
];

/**
 * A rule about a page's shape rather than a token in it, scoped to the pages it
 * governs. Each lands with the wave that makes it true and an **empty**
 * allowlist, so it never has to ratchet down.
 */
const STRUCTURAL: Record<string, { files: string[]; offends: (src: string) => boolean }> = {
  /* A listing owns its header: an in-page `PageHeader` with the title, the lede
     and the one primary, and no `usePageHeader` handing any of that up to the
     shell bar. Both halves matter — a page that renders the hero *and* still
     calls the hook gets two `<h1>`s, one from `page-header.tsx` and one from
     `AppShell`, silently. */
  'listing-shell-header': {
    files: LISTING_PAGES,
    offends: (src) => !/<PageHeader[\s/>]/.test(src) || /usePageHeader\(/.test(src),
  },
};

/**
 * Files already offending when this guard landed. **Only ever remove lines.**
 *
 * Two entries are permanent:
 *   - `layouts/AppShell.tsx` under `raw-hex` — `fill="#fff"` inside `TreeLogo`,
 *     white on the brand mark rather than a theme colour.
 *   - the native-`<select>` files under `field-class` — `fieldClass` is exported
 *     for exactly that and `Select` does not cover every case, so this rule
 *     does not reach zero.
 */
const ALLOW: Record<string, string[]> = {
  'raw-table': [
    'src/components/skills/SkillDiff.tsx',
    'src/pages/ExtensionsPage.tsx',
    'src/trust/TrustTimeline.tsx',
  ],
  'bare-label': [
    'src/components/attachments/AgentConfigSections.tsx',
    'src/components/attachments/AttachmentPicker.tsx',
    'src/components/attachments/PickerDialog.tsx',
    'src/components/knowledge/ExtensionConfigForm.tsx',
    'src/components/knowledge/SearchPlayground.tsx',
    'src/editor/CrewChatPanel.tsx',
    'src/editor/FlowSettingsDialog.tsx',
    'src/editor/ParamPanel.tsx',
    'src/editor/PublishControls.tsx',
    'src/editor/VersionHistoryDialog.tsx',
    'src/editor/chat/ChatBubbles.tsx',
    'src/layouts/AppShell.tsx',
    'src/pages/EvalsPage.tsx',
    'src/pages/FeedbackPage.tsx',
    'src/pages/FlowsPage.tsx',
    'src/pages/KnowledgeDetailPage.tsx',
    'src/pages/McpServerToolsSection.tsx',
    'src/pages/NewWorkflowDialog.tsx',
    'src/pages/RunDetailPage.tsx',
    'src/pages/RunsPage.tsx',
    'src/pages/SettingsPage.tsx',
    'src/pages/TemplatesPage.tsx',
    'src/pages/ToolDetailDrawer.tsx',
  ],
  'raw-textarea': [
    'src/components/create/PersonaFields.tsx',
    'src/components/editor/InstructionsEditor.tsx',
    'src/components/fields/paramFields.tsx',
    'src/components/knowledge/NewKnowledgeBaseWizard.tsx',
    'src/components/skills/NewSkillDialog.tsx',
    'src/components/skills/SkillImportDialog.tsx',
    'src/editor/CodeGenSection.tsx',
    'src/editor/ExpressionModeField.tsx',
    'src/editor/MemberInspector.tsx',
    'src/editor/ParamPanel.tsx',
    'src/editor/TestInputDialog.tsx',
    'src/editor/chat/ChatBubbles.tsx',
    'src/pages/AgentsPage.tsx',
    'src/pages/EvalsPage.tsx',
    'src/pages/ExtensionsPage.tsx',
    'src/pages/KnowledgeDetailPage.tsx',
    'src/pages/MemoriesPage.tsx',
    'src/pages/PolicyDetailPage.tsx',
    'src/pages/RunDetailPage.tsx',
    'src/pages/SettingsPage.tsx',
    'src/pages/ToolDetailDrawer.tsx',
    'src/pages/WidgetsPage.tsx',
    'src/trust/wizard/TestRuleStep.tsx',
    'src/trust/wizard/WriteRuleStep.tsx',
  ],
  'raw-input': [
    'src/components/attachments/AttachmentPicker.tsx',
    'src/components/attachments/PickerDialog.tsx',
    'src/components/knowledge/ExtensionConfigForm.tsx',
    'src/components/knowledge/SearchPlayground.tsx',
    'src/components/skills/SkillImportDialog.tsx',
    'src/components/upload/Dropzone.tsx',
    'src/editor/CommandPalette.tsx',
    'src/editor/CrewChatPanel.tsx',
    'src/editor/FlowSettingsDialog.tsx',
    'src/editor/MemberInspector.tsx',
    'src/editor/ModelPickerControl.tsx',
    'src/editor/NodeLibraryRail.tsx',
    'src/editor/NodePalette.tsx',
    'src/editor/NodePickerPopover.tsx',
    'src/editor/NodeSettingsSection.tsx',
    'src/editor/ParamPanel.tsx',
    'src/editor/chat/ChatBubbles.tsx',
    'src/layouts/AppShell.tsx',
    'src/pages/AgentDetailPage.tsx',
    'src/pages/EvalsPage.tsx',
    'src/pages/ExtensionsPage.tsx',
    'src/pages/FeedbackPage.tsx',
    'src/pages/FlowEditorPage.tsx',
    'src/pages/KnowledgeDetailPage.tsx',
    'src/pages/McpServerDetailPage.tsx',
    'src/pages/NewWorkflowDialog.tsx',
    'src/pages/RunDetailPage.tsx',
    'src/pages/RunsPage.tsx',
    'src/pages/SettingsPage.tsx',
    'src/pages/TemplatesPage.tsx',
    'src/pages/ToolDetailDrawer.tsx',
    'src/pages/WidgetsPage.tsx',
  ],
  'field-class': [
    'src/editor/FlowSettingsDialog.tsx',
    'src/editor/VersionHistoryDialog.tsx',
    'src/layouts/AppShell.tsx',
    'src/pages/EvalsPage.tsx',
    'src/pages/ExtensionsPage.tsx',
    'src/pages/FeedbackPage.tsx',
    'src/pages/FlowsPage.tsx',
    'src/pages/PolicyDetailPage.tsx',
    'src/pages/RunDetailPage.tsx',
    'src/pages/RunsPage.tsx',
    'src/pages/SettingsPage.tsx',
    'src/pages/TemplatesPage.tsx',
    'src/trust/wizard/TestRuleStep.tsx',
    'src/trust/wizard/WriteRuleStep.tsx',
  ],
  'arbitrary-type': [
    'src/pages/ExtensionsPage.tsx',
    'src/pages/TemplatesPage.tsx',
  ],
  'arbitrary-radius': [
    'src/pages/ExtensionsPage.tsx',
  ],
  'raw-hex': [
    'src/components/auth/AuthLayout.tsx',
    'src/layouts/AppShell.tsx',
    'src/pages/WidgetsPage.tsx',
  ],
  'deep-ui-import': [
    'src/pages/ExtensionsPage.tsx',
  ],
  'deprecated-grid': [
    'src/pages/AgentDetailPage.tsx',
    'src/pages/McpServerDetailPage.tsx',
    'src/pages/PolicyDetailPage.tsx',
    'src/pages/SkillDetailPage.tsx',
  ],
  'private-frame': [
    'src/pages/AgentDetailPage.tsx',
    'src/pages/McpServerDetailPage.tsx',
  ],
  'inline-grid-cols': [
    'src/pages/AgentDetailPage.tsx',
    'src/pages/KnowledgeDetailPage.tsx',
    'src/pages/McpServerDetailPage.tsx',
    'src/pages/PolicyDetailPage.tsx',
    'src/pages/SkillDetailPage.tsx',
  ],
  /* Structural rules land with the wave that makes them true, so this stays
     empty — there is nothing to ratchet down. */
  'listing-shell-header': [],
  'loading-text': [
    'src/components/knowledge/KnowledgeGraph.tsx',
    'src/components/runs/AgentTracePanel.tsx',
    'src/editor/AgentConfigDrawer.tsx',
    'src/editor/InsertDataMenu.tsx',
    'src/editor/VersionHistoryDialog.tsx',
    'src/pages/AssetsPage.tsx',
    'src/pages/BudgetsPage.tsx',
    'src/pages/CredentialsPage.tsx',
    'src/pages/DashboardPage.tsx',
    'src/pages/EvalsPage.tsx',
    'src/pages/FeedbackPage.tsx',
    'src/pages/FlowEditorPage.tsx',
    'src/pages/MemoriesPage.tsx',
    'src/pages/ModelsPage.tsx',
    'src/pages/ObservabilityPage.tsx',
    'src/pages/PersonasPage.tsx',
    'src/pages/PolicyDetailPage.tsx',
    'src/pages/ProposalsPage.tsx',
    'src/pages/RoutingPage.tsx',
    'src/pages/RunDetailPage.tsx',
    'src/pages/RunsPage.tsx',
    'src/pages/SettingsPage.tsx',
    'src/pages/TemplatesPage.tsx',
    'src/pages/ToolsPage.tsx',
    'src/pages/WidgetsPage.tsx',
    'src/trust/RuleGroups.tsx',
    'src/trust/wizard/PickChecksStep.tsx',
  ],};

/** Everything the two benchmarks govern, minus the library and the specimens. */
const FILES = globSync('src/{pages,layouts,trust,editor,components}/**/*.tsx')
  // A test asserting `getByText('Loading…')` is not a violation.
  .filter((file) => !/\.test\.tsx?$/.test(file))
  // Specimen pages print off-scale type *as* the specimen.
  .filter((file) => !file.startsWith('src/pages/foundations/'))
  // Where the raw markup is supposed to be.
  .filter((file) => !file.startsWith('src/components/ui/'))
  .sort();

function offenders(rule: string): string[] {
  const structural = STRUCTURAL[rule];
  if (structural) {
    return structural.files.filter((file) => structural.offends(readFileSync(file, 'utf8')));
  }
  const pattern = RULES[rule];
  return FILES.filter((file) => pattern.test(readFileSync(file, 'utf8')));
}

const RULE_IDS = [...Object.keys(RULES), ...Object.keys(STRUCTURAL)];

describe('page conformance', () => {
  it('scans a plausible number of files', () => {
    // A glob that silently matches nothing would make every rule below pass.
    expect(FILES.length).toBeGreaterThan(100);
  });

  it.each(RULE_IDS)('%s: no offender outside the allowlist', (rule) => {
    const allowed = new Set(ALLOW[rule] ?? []);
    expect(offenders(rule).filter((file) => !allowed.has(file))).toEqual([]);
  });

  /* The ratchet. An allowlisted file that is now clean must lose its line in
     the same commit that cleaned it — otherwise the list rots into a set of
     exceptions nobody has read. */
  it.each(RULE_IDS)('%s: allowlist holds no file that is already clean', (rule) => {
    const current = new Set(offenders(rule));
    expect((ALLOW[rule] ?? []).filter((file) => !current.has(file))).toEqual([]);
  });

  it('allowlist names no rule that does not exist', () => {
    const known = new Set(RULE_IDS);
    expect(Object.keys(ALLOW).filter((rule) => !known.has(rule))).toEqual([]);
  });

  /* A structural rule is only as good as its file list. Rename a page without
     renaming it here and the rule quietly stops covering it — which reads as a
     pass, the worst way for a guard to fail. */
  it.each(Object.keys(STRUCTURAL))('%s: names only files the scan sees', (rule) => {
    const scanned = new Set(FILES);
    expect(STRUCTURAL[rule].files.filter((file) => !scanned.has(file))).toEqual([]);
  });
});
