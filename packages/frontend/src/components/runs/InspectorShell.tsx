/**
 * The right pane of every run view: **one shell, whatever ran** (run-view
 * consistency, 2026-11-14). A crew's step inspector (`StepInspector`) and a
 * workflow's step detail (`RunDetail`) were built apart and drifted: one had a
 * title, underline tabs on the left and Copy / Find / Link; the other a
 * sentence, pill tabs on the right and none of the tools. Both now draw this:
 *
 *   header      the step's title and where it sits (or a host's own header)
 *   tab row     underline tabs on the left; the host's `aside`, then Copy,
 *               Find and Link on the right
 *   find bar    when Find is on
 *   content     the open tab, scrolling under a fixed header and tab row
 *   footer      pinned below, for a host's actions
 *
 * What a tab *contains* stays the host's: a crew has a Prompt tab, a workflow
 * Logs and Values. The order is shared (Input before Output, Raw and Metadata
 * last) so a reader moving between a crew and a workflow finds each tab in the
 * same place. Which tab opens is the host's call.
 */

import { ChevronDown, ChevronUp, Link2, Search, X } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { Button } from '../ui/button';
import { CopyButton } from '../ui/copy-button';
import { Input } from '../ui/input';
import { LogBlock } from '../ui/log-block';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../ui/tabs';

export interface InspectorTab<T extends string> {
  value: T;
  label: string;
}

export interface InspectorShellProps<T extends string> {
  /** The accessible name of the pane: the step's title. */
  label: string;
  title?: ReactNode;
  /** Where the step sits: `Turn › lead`, `Run › enrich › format`. */
  subtitle?: ReactNode;
  /** Replaces the title block: the workflow's expanded header (tile, status,
   *  the walk through siblings). */
  header?: ReactNode;
  /** The tabs, in order. None (a run's own row, a step that never ran): the
   *  tools still show, over the content. */
  tabs: readonly InspectorTab<T>[];
  tab: T;
  onTabChange: (tab: T) => void;
  /** The URL that opens this step, for Link. Omitted: no Link. */
  link?: () => string;
  /** The host's own controls, left of Copy / Find / Link (the workflow's Pin). */
  aside?: ReactNode;
  /** Between the tab row and the open tab, outside what Copy copies. */
  above?: ReactNode;
  /** Pinned under the content. */
  footer?: ReactNode;
  children: ReactNode;
  testId?: string;
}

export function InspectorShell<T extends string>({
  label,
  title,
  subtitle,
  header,
  tabs,
  tab,
  onTabChange,
  link,
  aside,
  above,
  footer,
  children,
  testId,
}: InspectorShellProps<T>) {
  const [finding, setFinding] = useState(false);
  // State rather than a ref: the find bar searches the element, and has to be
  // handed it on the render that mounts it.
  const [contentEl, setContentEl] = useState<HTMLDivElement | null>(null);

  const tools = (
    <div className="ml-auto flex shrink-0 flex-wrap items-center justify-end gap-0.5 pb-0.5">
      {aside}
      <CopyButton
        label="Copy"
        title="Copy this tab"
        value={() => (contentEl?.innerText || contentEl?.textContent || '').trim()}
      />
      <Button
        variant="ghost"
        size="sm"
        title="Find in this step"
        aria-pressed={finding}
        icon={<Search className="h-4 w-4" aria-hidden />}
        onClick={() => setFinding((was) => !was)}
      >
        Find
      </Button>
      {link && (
        <CopyButton
          label="Link"
          title="Copy a link to this step"
          icon={<Link2 className="h-4 w-4" aria-hidden />}
          value={link}
        />
      )}
    </div>
  );

  const content = (
    <div className="min-h-0 flex-1 overflow-auto px-3 pb-3 pt-3">
      {above}
      <div ref={setContentEl}>{children}</div>
    </div>
  );

  return (
    <section
      className="flex h-full min-h-0 min-w-0 flex-col"
      data-testid={testId}
      aria-label={label}
    >
      {header ?? (
        <div className="shrink-0 px-3 pt-3">
          <p className="truncate text-base font-semibold text-ink">{title}</p>
          {subtitle && <p className="truncate text-xs text-ink-3">{subtitle}</p>}
        </div>
      )}
      {tabs.length > 0 ? (
        <Tabs
          value={tab}
          onValueChange={(value) => onTabChange(value as T)}
          className="flex min-h-0 flex-1 flex-col"
        >
          <div className="mt-2 flex shrink-0 flex-wrap items-end gap-2 px-2">
            <TabsList variant="underline">
              {tabs.map((each) => (
                <TabsTrigger key={each.value} value={each.value} className="px-2.5 py-1.5">
                  {each.label}
                </TabsTrigger>
              ))}
            </TabsList>
            {tools}
          </div>
          {finding && <FindBar root={contentEl} onClose={() => setFinding(false)} />}
          <TabsContent value={tab} className="flex min-h-0 flex-1 flex-col">
            {content}
          </TabsContent>
        </Tabs>
      ) : (
        <>
          <div className="mt-2 flex shrink-0 items-end gap-2 border-b border-line px-2">{tools}</div>
          {finding && <FindBar root={contentEl} onClose={() => setFinding(false)} />}
          {content}
        </>
      )}
      {footer}
    </section>
  );
}

/** A step's facts, as label / value rows. Empty values are left out. */
export function InspectorFacts({ rows }: { rows: ReadonlyArray<readonly [string, ReactNode]> }) {
  const shown = rows.filter(([, value]) => value !== null && value !== undefined && value !== '');
  return (
    <dl className="grid grid-cols-[max-content_1fr] gap-x-5 gap-y-1.5 text-sm">
      {shown.map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="text-ink-3">{key}</dt>
          <dd className="min-w-0 break-words text-ink-2">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The Raw tab: what was stored, as JSON. */
export function InspectorRaw({ value }: { value: unknown }) {
  return (
    <LogBlock wrap className="max-h-[32rem] overflow-auto px-3 py-2 text-xs">
      {JSON.stringify(value, null, 2)}
    </LogBlock>
  );
}

/** The editor URL that opens this run on this step: `?run=` is the run (a
 *  crew's turn) and `?step=` the step, which the crew pane and the workflow
 *  tree both pick on open. */
export function stepLink(href: string, runId: string, stepId: string): string {
  const url = new URL(href);
  url.searchParams.set('run', runId);
  url.searchParams.set('step', stepId);
  url.searchParams.delete('node');
  return url.toString();
}

/** The step a copied link names for this run, or null. */
export function linkedStepId(runId: string | null, search: string = window.location.search): string | null {
  if (!runId) return null;
  const params = new URLSearchParams(search);
  const step = params.get('step');
  return step && params.get('run') === runId ? step : null;
}

const FIND = 'step-find';
const FIND_CURRENT = 'step-find-current';

/** Every case-insensitive match of `query` in `root`'s text. A match split
 *  across two elements (a word half in bold) is not found. */
export function findRanges(root: Node, query: string): Range[] {
  const needle = query.toLocaleLowerCase();
  if (!needle) return [];
  const ranges: Range[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let text = walker.nextNode(); text; text = walker.nextNode()) {
    const hay = (text.nodeValue ?? '').toLocaleLowerCase();
    for (let at = hay.indexOf(needle); at !== -1; at = hay.indexOf(needle, at + needle.length)) {
      const range = document.createRange();
      range.setStart(text, at);
      range.setEnd(text, at + needle.length);
      ranges.push(range);
    }
  }
  return ranges;
}

/** The highlight registry, where the browser has one (jsdom doesn't). */
function highlights(): HighlightRegistry | null {
  return typeof CSS !== 'undefined' && 'highlights' in CSS && typeof Highlight !== 'undefined'
    ? CSS.highlights
    : null;
}

/**
 * F6: Find in this step. Matches are counted in the open tab and marked with
 * the CSS Highlight API, so the tab's markup is left alone; Enter and
 * Shift+Enter step through them. The tab's content can arrive after the query
 * (a model call's body loads), so it is searched again when it changes.
 */
function FindBar({ root, onClose }: { root: HTMLElement | null; onClose: () => void }) {
  const [query, setQuery] = useState('');
  const [ranges, setRanges] = useState<Range[]>([]);
  const [current, setCurrent] = useState(0);

  useEffect(() => {
    if (!root) return;
    const search = () => {
      setRanges(findRanges(root, query));
      setCurrent(0);
    };
    search();
    if (!query) return;
    const watch = new MutationObserver(search);
    watch.observe(root, { childList: true, subtree: true, characterData: true });
    return () => watch.disconnect();
  }, [root, query]);

  useEffect(() => {
    const registry = highlights();
    const at = ranges[current];
    if (registry) {
      registry.set(FIND, new Highlight(...ranges));
      if (at) registry.set(FIND_CURRENT, new Highlight(at));
      else registry.delete(FIND_CURRENT);
    }
    at?.startContainer.parentElement?.scrollIntoView?.({ block: 'nearest' });
    return () => {
      registry?.delete(FIND);
      registry?.delete(FIND_CURRENT);
    };
  }, [ranges, current]);

  const step = (by: number) =>
    setCurrent((was) => (ranges.length === 0 ? 0 : (was + by + ranges.length) % ranges.length));

  return (
    <div className="mt-2 flex shrink-0 items-center gap-1.5 px-3" role="search">
      <Input
        autoFocus
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault();
            step(event.shiftKey ? -1 : 1);
          } else if (event.key === 'Escape') {
            event.preventDefault();
            onClose();
          }
        }}
        placeholder="Find in this step"
        aria-label="Find in this step"
        className="h-8 flex-1 text-sm"
      />
      <span className="w-16 shrink-0 text-right text-xs tabular-nums text-ink-3" aria-live="polite">
        {query ? (ranges.length ? `${current + 1} of ${ranges.length}` : 'No matches') : ''}
      </span>
      <Button
        variant="ghost"
        size="sm"
        aria-label="Previous match"
        disabled={ranges.length === 0}
        icon={<ChevronUp className="h-4 w-4" aria-hidden />}
        onClick={() => step(-1)}
      />
      <Button
        variant="ghost"
        size="sm"
        aria-label="Next match"
        disabled={ranges.length === 0}
        icon={<ChevronDown className="h-4 w-4" aria-hidden />}
        onClick={() => step(1)}
      />
      <Button
        variant="ghost"
        size="sm"
        aria-label="Close find"
        icon={<X className="h-4 w-4" aria-hidden />}
        onClick={onClose}
      />
    </div>
  );
}
