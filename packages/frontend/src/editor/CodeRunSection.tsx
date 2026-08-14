/**
 * CN3 Run Code (T1.5) — the "Run code" affordance and result strip under the
 * Code node's editor.
 *
 * `useCodeRun` owns the call so the ParamPanel can hand the same `run` to both
 * the button and the editor's `Cmd/Ctrl-Enter` keymap. Results render in three
 * plain-language tabs: Output (the items the next step would receive), Logs
 * (captured `print`), and Error (a plain first line with the detail behind a
 * disclosure). Logs are rendered as text, never HTML — the server already
 * strips control characters (MC-8), and this keeps them inert on the way in.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { runCode, type CodeInputRow, type CodeTestResult } from '../lib/code';
import { schemaFromItems } from './schema-rows';
import { cn } from '../lib/utils';

type Tab = 'output' | 'logs' | 'error';

export interface CodeRunState {
  run: () => void;
  running: boolean;
  result: CodeTestResult | null;
  /** No flow id yet (an unsaved flow) — running is not possible. */
  disabled: boolean;
}

/** Runs the selected Code node against sample input. Reads the node's params
 *  through a ref so the keyboard shortcut always sends what is on screen, not
 *  what was there when the handler was created. */
export function useCodeRun(
  flowId: string | undefined,
  nodeId: string,
  values: Record<string, unknown>,
): CodeRunState {
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<CodeTestResult | null>(null);
  const valuesRef = useRef(values);
  valuesRef.current = values;

  const run = useCallback(() => {
    if (!flowId) return;
    const current = valuesRef.current;
    setRunning(true);
    runCode(flowId, nodeId, {
      code: typeof current.code === 'string' ? current.code : '',
      language: current.language === 'javascript' ? 'javascript' : 'python',
      input_data: Array.isArray(current.input_data) ? (current.input_data as CodeInputRow[]) : [],
      network:
        current.network === 'allowlist' || current.network === 'full' ? current.network : 'off',
      network_hosts: Array.isArray(current.network_hosts) ? current.network_hosts : [],
      timeout_s: typeof current.timeout_s === 'number' ? current.timeout_s : 30,
    })
      .then(setResult)
      .catch((cause: unknown) =>
        setResult({
          ok: false,
          error: cause instanceof Error ? cause.message : 'Something went wrong.',
          duration_ms: 0,
        }),
      )
      .finally(() => setRunning(false));
  }, [flowId, nodeId]);

  return { run, running, result, disabled: !flowId };
}

const PANEL_CLASS =
  'max-h-56 overflow-auto rounded-btn border border-line-2 bg-surface-2 p-2.5 font-mono text-sm leading-relaxed whitespace-pre-wrap break-words text-ink';

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={cn(
        'rounded-sm px-2 py-[3px] text-sm font-semibold',
        active ? 'bg-brand-soft text-brand-ink' : 'text-ink-3 hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  );
}

export function CodeRunSection({
  run,
  running,
  result,
  disabled,
  onFixWithAi,
  runButtonRef,
  onAdoptShape,
}: CodeRunState & {
  onFixWithAi?: () => void;
  /** So a Fix-with-AI apply can move focus here (CP-C4 decision 3). */
  runButtonRef?: React.Ref<HTMLButtonElement>;
  /** T3.10: write this run's shape into the step's output contract. */
  onAdoptShape?: (schema: unknown) => void;
}) {
  // The tab the user picked; until then the result decides (an error opens on
  // Error, a success on Output) so the interesting pane is always in front.
  const [picked, setPicked] = useState<Tab | null>(null);
  const active: Tab = picked ?? (result && !result.ok ? 'error' : 'output');
  const logs = result?.logs ?? [];
  // CP-C1 review: the panel above (language, Input Data, code, timeout,
  // internet access) is taller than the viewport, so a result rendered at the
  // bottom lands below the fold and the run looks like it did nothing.
  const strip = useRef<HTMLElement | null>(null);
  useEffect(() => {
    // Optional call: jsdom has no scrollIntoView, and this is a nicety — it
    // must never take the result strip down with it.
    if (result) strip.current?.scrollIntoView?.({ block: 'end', behavior: 'smooth' });
  }, [result]);

  return (
    <section ref={strip} className="flex flex-col gap-2">
      <hr className="border-line" />
      <div className="flex items-center gap-2">
        <button
          ref={runButtonRef}
          type="button"
          onClick={() => {
            setPicked(null);
            run();
          }}
          disabled={running || disabled}
          title={disabled ? 'Save this workflow first' : 'Run this step’s code (Cmd/Ctrl-Enter)'}
          className="rounded-btn bg-brand px-3 py-1.5 text-sm font-semibold text-white hover:bg-brand-hover disabled:opacity-50"
        >
          {running ? 'Running…' : '▶ Run code'}
        </button>
        {result && !running && (
          <span className="text-sm text-ink-3">Finished in {result.duration_ms} ms</span>
        )}
      </div>

      {!result && !running && (
        <p className="text-sm text-ink-3">Run your code to see its output here.</p>
      )}

      {result && (
        <>
          <div role="tablist" className="flex items-center gap-1">
            <TabButton active={active === 'output'} onClick={() => setPicked('output')}>
              Output
            </TabButton>
            <TabButton active={active === 'logs'} onClick={() => setPicked('logs')}>
              Logs{logs.length > 0 ? ` (${logs.length})` : ''}
            </TabButton>
            {!result.ok && (
              <TabButton active={active === 'error'} onClick={() => setPicked('error')}>
                Error
              </TabButton>
            )}
          </div>

          {active === 'output' &&
            (result.ok ? (
              <>
                <pre className={PANEL_CLASS}>{JSON.stringify(result.items ?? [], null, 2)}</pre>
                {onAdoptShape && (result.items?.length ?? 0) > 0 && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onAdoptShape(schemaFromItems(result.items ?? []))}
                      className="rounded-btn border border-line-2 px-2.5 py-1.5 text-sm font-semibold text-ink-2 hover:bg-surface-2"
                    >
                      Use this shape
                    </button>
                    {/* Windmill infers a code step's *inputs* from its
                        signature; no orchestrator infers its outputs, so a
                        substring step's downstream fields are a mystery
                        everywhere. One click closes that, and the result is
                        editable rows — a statement the author has seen, not a
                        guess the product made silently. */}
                    <span className="text-sm text-ink-3">
                      Fills “What this step produces”, so later steps can offer these fields.
                    </span>
                  </div>
                )}
              </>
            ) : (
              <p className="text-sm text-ink-3">
                This run didn’t finish, so there’s no output. See the Error tab.
              </p>
            ))}

          {active === 'logs' &&
            (logs.length > 0 ? (
              <pre className={PANEL_CLASS}>{logs.join('\n')}</pre>
            ) : (
              <p className="text-sm text-ink-3">
                Nothing logged. Add <code className="font-mono text-ink-2">print()</code> to your
                code to see output here.
              </p>
            ))}

          {active === 'error' && !result.ok && (
            <div className="flex flex-col gap-1.5">
              <p className="text-sm font-[650] text-danger-ink">
                {result.error ?? 'Something went wrong.'}
              </p>
              {/* CN7/T4.3: offered only on a failure, and only ever as a
                  proposal — it opens the same preview-then-Apply flow. */}
              {onFixWithAi && (
                <button
                  type="button"
                  onClick={onFixWithAi}
                  className="self-start rounded-sm border border-line-2 px-2 py-[3px] text-sm font-semibold text-brand-ink hover:bg-brand-soft"
                >
                  ✦ Fix with AI
                </button>
              )}
              {result.detail && result.detail !== result.error && (
                <details>
                  <summary className="cursor-pointer text-sm text-ink-3">Show details</summary>
                  <pre className={cn(PANEL_CLASS, 'mt-1.5')}>{result.detail}</pre>
                </details>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
