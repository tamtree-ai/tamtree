/**
 * C8: what a finished run produced, under the hero and above the tiles, so the
 * page opens on the answer rather than on four measurements of it.
 *
 * A crew run shows what was asked and the lead's answer, full width: in the
 * conversation pane below it is a bubble clipped to a third of the page (K4).
 * A workflow run shows a **preview** of its assembled output, not all of it.
 * The page once printed the whole output inline and dropped it, because it is
 * the last step's output and the step pane already draws that, so the same JSON
 * sat twice on one page. A preview is the answer to "what came out" at a glance;
 * the full items stay one click away in the steps.
 *
 * Shown for a run that succeeded and produced something. A run still going,
 * waiting or failed has the banner to speak for it, and `runs.output_ref` is
 * written on success only.
 */

import { FileOutput, MessageSquareText } from 'lucide-react';

import { Markdown } from '../templates/ReadmeMarkdown';
import { CopyButton } from '../ui/copy-button';
import { ExpandableText } from '../ui/expandable-text';
import { Section } from '../ui/section';

/** Items shown from the output's first port: enough to recognise the shape. */
export const RESULT_PREVIEW_ITEMS = 3;

export type RunResultProps =
  | { kind: 'crew'; asked: string | null; answer: string }
  | { kind: 'workflow'; ports: [string, { json: unknown }[]][] };

/** The preview's text and the sentence under it, for the output's first port. */
export function outputPreview(ports: [string, { json: unknown }[]][]): {
  text: string;
  note: string;
} | null {
  const [port, items] = ports[0] ?? [];
  if (!port || !items?.length) return null;
  const shown = items.slice(0, RESULT_PREVIEW_ITEMS);
  const text = JSON.stringify(
    shown.length === 1 ? shown[0].json : shown.map((item) => item.json),
    null,
    2,
  );
  const count = `${items.length} ${items.length === 1 ? 'item' : 'items'}`;
  const where = port === 'main' ? '' : ` on ${port}`;
  const more = items.length > shown.length ? `, the first ${shown.length} shown` : '';
  const rest = ports.length - 1;
  const others = rest > 0 ? ` ${rest} more ${rest === 1 ? 'output' : 'outputs'} in the steps below.` : '';
  return { text, note: `${count}${where}${more}.${others}` };
}

export function RunResult(props: RunResultProps) {
  if (props.kind === 'crew') {
    return (
      <Section
        icon={MessageSquareText}
        title="The answer"
        actions={<CopyButton label="Copy" value={props.answer} />}
      >
        <div data-testid="run-result" className="flex flex-col gap-3 p-4">
          {props.asked && (
            <ExpandableText
              lines={2}
              className="text-sm text-ink-2"
              prefix={<span className="mr-1.5 font-semibold text-ink-3">Asked</span>}
              text={props.asked}
            />
          )}
          <Markdown className="text-sm leading-[1.55] text-ink" source={props.answer} />
        </div>
      </Section>
    );
  }
  const preview = outputPreview(props.ports);
  if (!preview) return null;
  return (
    <Section
      icon={FileOutput}
      title="What it produced"
      description={preview.note}
      actions={<CopyButton label="Copy" value={preview.text} />}
    >
      <div data-testid="run-result" className="p-4">
        <ExpandableText lines={6} className="whitespace-pre font-mono text-xs text-ink" text={preview.text} />
      </div>
    </Section>
  );
}
