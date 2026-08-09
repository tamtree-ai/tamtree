/**
 * "What would this change?" — one unified diff, used by both places that ask
 * (T11's refine suggestions, T12's update review).
 *
 * Unified rather than side-by-side on purpose: a SKILL.md is prose, the changes
 * are usually a sentence here and a bullet there, and two panes scrolling apart
 * make a reader do the alignment the diff was supposed to do for them. Every
 * changed line is marked `+`/`−` *and* washed in a tone, because colour alone is
 * not a signal (TC-D9).
 */

import { collapseContext, diffSummary, lineDiff } from '../../lib/line-diff';
import { cn } from '../../lib/utils';

const ROW_TONE = {
  added: 'bg-good-soft text-good-ink',
  removed: 'bg-critical-soft text-critical-ink',
  context: 'text-ink-2',
} as const;

const MARKER = { added: '+', removed: '−', context: ' ' } as const;

export function SkillDiff({
  before,
  after,
  /** Show the unchanged stretches too. Off by default — a reader comparing two
   *  revisions wants the edits, not the eighty lines between them. */
  full = false,
  /** Off when the caller already states the magnitude in its own header — two
   *  copies of "1 line added" a centimetre apart is noise, not emphasis. */
  showSummary = true,
  className,
}: {
  before: string;
  after: string;
  full?: boolean;
  showSummary?: boolean;
  className?: string;
}) {
  const all = lineDiff(before, after);
  const summary = diffSummary(all);
  const shown = full ? all : collapseContext(all);

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      {showSummary && <p className="text-[12px] text-ink-3">{summary}</p>}
      {shown.length === 0 ? (
        <p className="rounded-[8px] border border-hairline bg-surface-2 px-3 py-2.5 text-[12.5px] text-ink-3">
          The two documents are identical.
        </p>
      ) : (
        <div className="max-h-[340px] overflow-auto rounded-[8px] border border-hairline bg-surface-2">
          <table className="w-full border-collapse font-mono text-[11.5px] leading-[1.7]">
            <tbody>
              {shown.map((line, index) => (
                <tr key={`${line.op}-${line.left}-${line.right}-${index}`} className={ROW_TONE[line.op]}>
                  <td className="w-9 shrink-0 border-r border-hairline px-1.5 text-right align-top text-ink-3 tabular-nums select-none">
                    {line.left ?? ''}
                  </td>
                  <td className="w-9 shrink-0 border-r border-hairline px-1.5 text-right align-top text-ink-3 tabular-nums select-none">
                    {line.right ?? ''}
                  </td>
                  <td className="w-4 pl-2 align-top select-none">{MARKER[line.op]}</td>
                  <td className="w-full py-px pr-3 align-top whitespace-pre-wrap">
                    {line.text || ' '}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
