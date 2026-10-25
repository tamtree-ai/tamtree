/**
 * Workbench redesign S5 (UQ2): what the step will do, in one sentence, rebuilt
 * live from its params — *Finds rows in **Sheet1** where **Title** is
 * `{{topic}}`.* A form makes the reader assemble the meaning; this states it.
 *
 * It is read-only and sits above the real fields, never in place of them.
 * Each node type supplies its own template; a type without one gets no
 * callout, and a template that cannot say something true yet (no sheet
 * chosen, no URL typed) returns null rather than a sentence with holes in it.
 *
 * The first templates are the five UQ2 named: Sheets (the Records steps and
 * Append row), HTTP Request, Chat, Set Fields and Code.
 */
import { Info } from 'lucide-react';
import { Fragment, type ReactNode } from 'react';

import { AdvisoryStrip } from './StepCard';

/** One run of the sentence: plain, a value set in bold, or code. */
export type SummaryPart = string | { strong: string } | { code: string };

type Template = (params: Record<string, unknown>) => SummaryPart[] | null;

const OPERATOR_WORDS: Record<string, string> = {
  eq: 'is',
  ne: 'is not',
  contains: 'contains',
  not_contains: 'does not contain',
  starts_with: 'starts with',
  is_empty: 'is empty',
  not_empty: 'is not empty',
  gt: 'is more than',
  gte: 'is at least',
  lt: 'is less than',
  lte: 'is at most',
  in: 'is one of',
  not_in: 'is none of',
};

const text = (value: unknown): string | null =>
  typeof value === 'string' && value.trim() ? value.trim() : null;

const objectOf = (value: unknown): Record<string, unknown> => {
  if (value && typeof value === 'object' && !Array.isArray(value)) return value as Record<string, unknown>;
  if (typeof value === 'string') {
    try {
      const parsed: unknown = JSON.parse(value);
      return parsed && typeof parsed === 'object' && !Array.isArray(parsed)
        ? (parsed as Record<string, unknown>)
        : {};
    } catch {
      return {};
    }
  }
  return {};
};

const listOf = (value: unknown): unknown[] => {
  if (Array.isArray(value)) return value;
  if (typeof value === 'string') {
    try {
      const parsed: unknown = JSON.parse(value);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }
  return [];
};

/** `A`, `A and B`, `A, B and C` — each name in bold. */
function namesList(names: string[], joiner = 'and'): SummaryPart[] {
  const out: SummaryPart[] = [];
  names.forEach((name, index) => {
    if (index > 0) out.push(index === names.length - 1 ? ` ${joiner} ` : ', ');
    out.push({ strong: name });
  });
  return out;
}

/** " where **Title** is `{{topic}}` and **Status** is empty". */
function conditions(params: Record<string, unknown>): SummaryPart[] {
  const filters = listOf(params.filters)
    .map((entry) => objectOf(entry))
    .filter((entry) => text(entry.column));
  if (filters.length === 0) return [];
  const joiner = params.match === 'any' ? ' or ' : ' and ';
  const out: SummaryPart[] = [' where '];
  filters.forEach((filter, index) => {
    if (index > 0) out.push(joiner);
    out.push({ strong: text(filter.column)! }, ` ${OPERATOR_WORDS[String(filter.op)] ?? String(filter.op ?? 'is')}`);
    const value = filter.value;
    if (value !== undefined && value !== null && value !== '' && !['is_empty', 'not_empty'].includes(String(filter.op))) {
      out.push(' ', { code: typeof value === 'string' ? value : JSON.stringify(value) });
    }
  });
  return out;
}

function sheetOf(params: Record<string, unknown>): SummaryPart | null {
  const sheet = text(objectOf(params.location).sheet);
  return sheet ? { strong: sheet } : null;
}

const TEMPLATES: Record<string, Template> = {
  'tamtree.records_find': (params) => {
    const sheet = sheetOf(params);
    if (!sheet) return null;
    const limit = typeof params.limit === 'number' ? params.limit : 100;
    return [
      limit === 1 ? 'Finds the first row in ' : limit > 0 ? `Finds up to ${limit} rows in ` : 'Finds every row in ',
      sheet,
      ...conditions(params),
      '. Nothing is changed.',
    ];
  },
  'tamtree.records_claim': (params) => {
    const sheet = sheetOf(params);
    return sheet ? ['Takes the next row in ', sheet, ...conditions(params), ' and marks it as taken.'] : null;
  },
  'tamtree.records_update': (params) => {
    const sheet = sheetOf(params);
    return sheet ? ['Updates the record each item came from, in ', sheet, '.'] : null;
  },
  'tamtree.records_add': (params) => {
    const sheet = sheetOf(params);
    return sheet ? ['Adds a row to ', sheet, ' for each input item.'] : null;
  },
  'tamtree.google_sheets_append': () => ['Adds a row to the sheet for each input item.'],
  'tamtree.http_request': (params) => {
    const url = text(params.url);
    if (!url) return null;
    const method = text(params.method)?.toUpperCase() ?? 'GET';
    return ['Sends a ', { strong: method }, ' request to ', { code: url }, ' for each input item.'];
  },
  'tamtree.llm_chat': (params) => {
    const model = text(params.model_profile);
    return [
      'Sends the prompt to ',
      model ? { strong: model } : 'the workspace’s default model',
      ' for each input item and outputs the reply.',
    ];
  },
  'tamtree.set': (params) => {
    const names = Object.keys(objectOf(params.fields)).filter(Boolean);
    if (names.length === 0) return null;
    const shown = names.length > 4 ? [...names.slice(0, 3), `${names.length - 3} more`] : names;
    return [
      'Sets ',
      ...namesList(shown),
      ' on every item',
      params.keep_only_set === true ? ', dropping every other field.' : ', keeping the fields already there.',
    ];
  },
  'tamtree.code': (params) => [
    'Runs your ',
    { strong: params.language === 'javascript' ? 'JavaScript' : 'Python' },
    ' in a sandbox and outputs what it returns.',
  ],
};

/** The sentence for `nodeType` with these params, or null for none. */
export function stepSummary(nodeType: string, params: Record<string, unknown>): SummaryPart[] | null {
  return TEMPLATES[nodeType]?.(params) ?? null;
}

/** The parts as one plain line, for tests and screen-reader checks. */
export function summaryText(parts: readonly SummaryPart[]): string {
  return parts
    .map((part) => (typeof part === 'string' ? part : 'strong' in part ? part.strong : part.code))
    .join('');
}

export function StepSummary({
  nodeType,
  params,
}: {
  nodeType: string;
  params: Record<string, unknown>;
}): ReactNode {
  const parts = stepSummary(nodeType, params);
  if (!parts) return null;
  return (
    <div data-testid="step-summary">
      <AdvisoryStrip icon={Info} className="text-sm">
        {parts.map((part, index) => (
          <Fragment key={index}>
            {typeof part === 'string' ? (
              part
            ) : 'strong' in part ? (
              <strong className="font-semibold text-ink">{part.strong}</strong>
            ) : (
              <code className="rounded-sm bg-surface px-1 font-mono text-xs text-ink">{part.code}</code>
            )}
          </Fragment>
        ))}
      </AdvisoryStrip>
    </div>
  );
}
