/**
 * P1.3 "Test a question" — the KB playground (demo v2.1 `knowledge-detail.html`
 * right column).
 *
 * The point of the card is stated in its own subtitle: *see exactly what agents
 * would find*. Retrieval is otherwise invisible until an agent answers badly,
 * at which point there is no way to tell a bad KB from a bad prompt. So this
 * runs the same `KnowledgeRetrievalService` an agent's `knowledge.search` goes
 * through (P1.2), and echoes back the config it actually used — because the
 * surprising result is usually a KB default the user forgot rather than the
 * ranking itself.
 *
 * Two vocabulary rules this file exists to honour:
 *
 * - The alpha control is labelled **Keywords <-> Meaning**, never "alpha". Its
 *   value is a retrieval-theory term; its meaning is a plain-language question
 *   about how the user wants to search.
 * - The per-result percentage is a **match**, never a "confidence". RRF scores
 *   are reciprocal ranks: meaningful *relative to each other* within one result
 *   set and meaningless as an absolute. Calling 60% "confidence" would invite
 *   exactly the reading the number cannot support.
 */

import { useMutation } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import {
  distanceMetricLabel,
  searchKnowledgeBase,
  RETRIEVER_MODES,
  RETRIEVER_MODE_LABEL,
  type KnowledgeBase,
  type RetrieverMode,
  type SearchChunk,
  type SearchUsedConfig,
} from '../lib/knowledge';
import { cn } from '../lib/utils';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select';
import { Slider } from './ui/slider';

/** Escape a query term before it goes into a `RegExp` — a query is free text,
 *  and `c++` or `a(b` would otherwise throw rather than highlight. */
function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * Highlight the query's terms inside a chunk, client-side.
 *
 * Deliberately not asking the server for offsets: the backend match is
 * stemmed/tokenized (`plainto_tsquery`) and a dense hit may share no literal
 * term at all, so any highlight is an approximation. Doing it here keeps that
 * honest — it is a reading aid over text the user can see in full, not a claim
 * about why the chunk matched. That claim is what the explain bars are for.
 */
function Highlighted({ text, query }: { text: string; query: string }) {
  const terms = query
    .toLowerCase()
    .split(/\s+/)
    .filter((term) => term.length > 1)
    .map(escapeRegExp);
  if (terms.length === 0) return <>{text}</>;

  const pattern = new RegExp(`(${terms.join('|')})`, 'gi');
  return (
    <>
      {text.split(pattern).map((part, index) =>
        // Split with a capture group puts the delimiters at odd indices.
        index % 2 === 1 ? (
          <mark key={index} className="rounded-[3px] bg-brand-glow px-0.5 text-ink">
            {part}
          </mark>
        ) : (
          <Fragment key={index}>{part}</Fragment>
        ),
      )}
    </>
  );
}

/** "Meaning rank #2 · Keyword rank #7", with an absent rank spelled out rather
 *  than hidden — "not matched by keywords" is the most informative thing the
 *  explain view can say, and it is exactly what a missing value would swallow. */
function ExplainBars({ chunk }: { chunk: SearchChunk }) {
  const rows: [string, number | null, string][] = [
    ['Meaning', chunk.dense_rank, 'not matched by meaning'],
    ['Keyword', chunk.keyword_rank, 'not matched by keywords'],
  ];
  return (
    <div className="mt-2 grid gap-1.5">
      {rows.map(([label, rank, absent]) => (
        <div key={label} className="flex items-center gap-2 text-[11.5px]">
          <span className="w-16 shrink-0 text-ink-3">{label}</span>
          {rank === null ? (
            <span className="text-ink-3 italic">{absent}</span>
          ) : (
            <>
              <span
                className="h-1.5 rounded-full bg-brand"
                // Rank 1 is a full bar and later ranks shrink hyperbolically,
                // mirroring RRF's own 1/(k+rank) shape rather than implying a
                // linear score the ranks do not carry.
                style={{ width: `${Math.max(6, 100 / rank)}%` }}
                data-testid={`rank-bar-${label.toLowerCase()}`}
              />
              <span className="text-ink-3">#{rank}</span>
            </>
          )}
        </div>
      ))}
    </div>
  );
}

function UsedSummary({ used }: { used: SearchUsedConfig }) {
  return (
    <p className="mt-2 text-[11.5px] text-ink-3">
      Searched with {RETRIEVER_MODE_LABEL[used.mode as RetrieverMode] ?? used.mode} · top {used.k} ·{' '}
      {distanceMetricLabel(used.distance_metric)}
      {used.alpha !== null && ` · balance ${Math.round(used.alpha * 100)}% meaning`}
      {used.embed_profile && ` · ${used.embed_profile}`}
    </p>
  );
}

export function SearchPlayground({ kb }: { kb: KnowledgeBase }) {
  const [query, setQuery] = useState('');
  const [tuningOpen, setTuningOpen] = useState(false);
  const [mode, setMode] = useState<RetrieverMode>(kb.retriever_mode as RetrieverMode);
  const [topK, setTopK] = useState(String(kb.retriever_top_k));
  const [threshold, setThreshold] = useState(
    kb.retriever_min_score === null ? '' : String(kb.retriever_min_score),
  );
  // Starts from the KB's own balance; `null` there means unweighted, which the
  // slider shows as the midpoint without claiming the user chose it.
  const [alpha, setAlpha] = useState(kb.retriever_hybrid_alpha ?? 0.5);
  const [explain, setExplain] = useState(false);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const search = useMutation({
    mutationFn: () =>
      searchKnowledgeBase(kb.id, {
        query: query.trim(),
        mode,
        k: Number(topK),
        threshold: threshold.trim() === '' ? null : Number(threshold),
        // Only hybrid fuses two lists, so sending a balance in any other mode
        // would be a setting with nowhere to apply.
        alpha: mode === 'hybrid' ? alpha : null,
        explain,
      }),
  });

  const chunks = search.data?.chunks ?? [];
  // Match % is relative to the best hit in *this* result set — see the module
  // docstring on why it is a match and not a confidence.
  const maxScore = chunks.length > 0 ? Math.max(...chunks.map((c) => c.score)) : 0;
  const canSearch = query.trim() !== '' && !search.isPending;

  const submit = () => {
    if (canSearch) search.mutate();
  };

  return (
    <section className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Test a question</h3>
      <p className="mt-0.5 text-xs text-ink-3">See exactly what agents would find.</p>

      <div className="mt-3 flex gap-2">
        <Input
          aria-label="Question"
          placeholder="What does the policy say about refunds?"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              submit();
            }
          }}
        />
        <Button size="sm" disabled={!canSearch} onClick={submit}>
          {search.isPending ? 'Searching…' : 'Search'}
        </Button>
      </div>

      <button
        type="button"
        className="mt-2 text-[11.5px] text-brand hover:underline"
        onClick={() => setTuningOpen((open) => !open)}
        aria-expanded={tuningOpen}
      >
        {tuningOpen ? 'Hide tuning' : 'Tuning'}
      </button>

      {tuningOpen && (
        <div className="mt-2 grid gap-3 rounded border border-hairline bg-nested p-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`pg-mode-${kb.id}`}>Search mode</Label>
              <Select value={mode} onValueChange={(value) => setMode(value as RetrieverMode)}>
                <SelectTrigger id={`pg-mode-${kb.id}`} aria-label="Search mode">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {RETRIEVER_MODES.map((value) => (
                    <SelectItem key={value} value={value}>
                      {RETRIEVER_MODE_LABEL[value]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`pg-k-${kb.id}`}>Results</Label>
              <Input
                id={`pg-k-${kb.id}`}
                type="number"
                min={1}
                max={50}
                value={topK}
                onChange={(event) => setTopK(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`pg-threshold-${kb.id}`}>Relevance floor</Label>
              <Input
                id={`pg-threshold-${kb.id}`}
                type="number"
                min={0}
                step={0.01}
                placeholder="none"
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
              />
            </div>
          </div>

          {mode === 'hybrid' && (
            <div className="flex flex-col gap-1">
              <Label htmlFor={`pg-alpha-${kb.id}`}>Keywords ↔ Meaning</Label>
              <Slider
                id={`pg-alpha-${kb.id}`}
                aria-label="Keywords to Meaning"
                min={0}
                max={1}
                step={0.05}
                value={[alpha]}
                onValueChange={([next]) => setAlpha(next)}
              />
              <div className="flex justify-between text-[11px] text-ink-3">
                <span>Keywords</span>
                <span>{Math.round(alpha * 100)}% meaning</span>
                <span>Meaning</span>
              </div>
            </div>
          )}

          <label className="flex items-center gap-2 text-[11.5px] text-ink-2">
            <input
              type="checkbox"
              checked={explain}
              onChange={(event) => setExplain(event.target.checked)}
            />
            Show why each result matched
          </label>
        </div>
      )}

      {search.isError && (
        <p className="mt-3 text-sm text-critical-ink">
          {search.error instanceof Error ? search.error.message : 'Something went wrong.'}
        </p>
      )}

      {search.isSuccess && search.data && (
        <div className="mt-3">
          {chunks.length === 0 ? (
            <p className="text-sm text-ink-3">No matches — try lowering the relevance floor.</p>
          ) : (
            <ol className="grid gap-3">
              {chunks.map((chunk, index) => {
                const isOpen = expanded[chunk.id] ?? false;
                const metadataKeys = Object.keys(chunk.metadata ?? {});
                return (
                  <li key={chunk.id} className="rounded border border-hairline bg-surface p-3">
                    <div className="flex items-baseline justify-between gap-3">
                      <span className="truncate text-[12.5px] font-medium text-ink">
                        {index + 1}. {chunk.document_title || 'Untitled document'}
                      </span>
                      <span className="shrink-0 text-[11.5px] text-ink-3">
                        {maxScore > 0 ? Math.round((chunk.score / maxScore) * 100) : 0}% match
                      </span>
                    </div>
                    <p
                      className={cn(
                        'mt-1.5 whitespace-pre-wrap text-[12.5px] text-ink-2',
                        !isOpen && 'line-clamp-6',
                      )}
                    >
                      <Highlighted text={chunk.text} query={query} />
                    </p>
                    <button
                      type="button"
                      className="mt-1 text-[11px] text-brand hover:underline"
                      onClick={() =>
                        setExpanded((current) => ({ ...current, [chunk.id]: !isOpen }))
                      }
                    >
                      {isOpen ? 'Show less' : 'Show more'}
                    </button>
                    {metadataKeys.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {metadataKeys.map((key) => (
                          <span
                            key={key}
                            className="rounded-full bg-nested px-2 py-0.5 text-[11px] text-ink-3"
                          >
                            {key}: {String(chunk.metadata[key])}
                          </span>
                        ))}
                      </div>
                    )}
                    {explain && <ExplainBars chunk={chunk} />}
                  </li>
                );
              })}
            </ol>
          )}
          <UsedSummary used={search.data.used} />
        </div>
      )}
    </section>
  );
}
