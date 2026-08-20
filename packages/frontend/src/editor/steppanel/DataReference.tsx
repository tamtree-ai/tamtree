/**
 * Everything a Code step can read, in one popover, insertable.
 *
 * ## What this replaces and why it is not just a bigger picker
 *
 * B2 shipped `VariablePicker`: one binding of three, in the editor's status bar.
 * It was the right shape and the wrong scope. `variables` is the binding an
 * author reaches for occasionally; `items` is the one they reach for on
 * *every step*, and it had no affordance anywhere in the product — not in the
 * picker, not in the `@` popup, not in the Input card, whose click-to-insert
 * writes `{{ }}` expressions into param fields and cannot write code.
 *
 * So the picker grows two groups and becomes the answer to a bigger question:
 * not "what variables are declared" but **"what can my code see"**. That is the
 * question someone opening a blank Code step actually has, and until now the
 * product's answer was a manifest description they never read.
 *
 * ## Three rules carried forward from B2, none of them negotiable
 *
 * - **One speller.** Every string this component inserts comes from
 *   `code-accessors.ts` — the same functions the `@` popup applies and (next
 *   phase) the Input pane will. Three surfaces writing three spellings of one
 *   read is the bug that module exists to make impossible.
 * - **Warn, don't hide.** A group with nothing in it renders its empty state
 *   and the way to fill it. The `@` popup stays suppressed when there is
 *   nothing to say, because a popup that opens to report absence teaches you to
 *   stop typing the character; the button never is, because its empty state is
 *   the only thing that teaches a first-time author the binding exists.
 * - **The hint travels with the control.** The trigger's title names `@`, which
 *   is how an editor graduates people from clicking to typing.
 *
 * ## The one thing this says that the mockup did not
 *
 * The incoming group carries the loop form beside the subscript form.
 * `items[0]["json"]["email"]` is what you want while writing — the value is on screen
 * in front of you — and it is wrong for a step that receives fifty items,
 * silently, in a way that looks like success. Offering only the convenient half
 * is how a product teaches a bug.
 *
 * Insert is the catalogue. Incoming fields, this-step names and flow variables
 * live here; they are not restated on cards above the editor.
 */

import { ChevronRight, Database, Inbox, Repeat, SlidersHorizontal } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { Popover, PopoverContent, PopoverTrigger } from '../../components/ui';
import { cn } from '../../lib/utils';
import type { CodeLanguage } from '../CodeEditor';
import {
  inputAccessor,
  itemAccessor,
  itemLoopSnippet,
  variableAccessor,
} from './code-accessors';
import type { CodeDataSources } from './code-data';

export interface DataReferenceProps {
  language: CodeLanguage;
  data: CodeDataSources;
  /** Insert at the caret. The component never formats the text itself — it
   *  picks which accessor function to call and hands the result over. */
  onInsert: (text: string) => void;
  /** Opens Flow settings, from the Flow empty state. */
  onEditVariables?: () => void;
  /** Appends an empty Input row, from This step → + Add. */
  onAddInput?: () => void;
  /** Fired when the popover first opens — the panel's contract fetch is lazy
   *  (`use-step-contract.ts`), so this is what makes a never-run step's field
   *  names arrive at all. */
  onWantData?: () => void;
  className?: string;
}

/** A group heading with its binding beside it. The accessor is on the heading
 *  rather than repeated on every row: the rows differ by name, and printing the
 *  common half forty times is noise you learn to skip. */
function Group({
  icon: Icon,
  title,
  binding,
  note,
  action,
  children,
}: {
  icon: typeof Inbox;
  title: string;
  binding: string;
  note?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="border-t border-line py-1 first:border-t-0">
      <div className="flex items-baseline gap-1.5 px-3 py-1">
        <Icon className="size-3.5 shrink-0 self-center text-ink-3" aria-hidden />
        <span className="text-xs font-semibold tracking-[.06em] text-ink-3 uppercase">{title}</span>
        <code className="ml-auto font-mono text-xs text-ink-3">{binding}</code>
        {action}
      </div>
      {note && <p className="px-3 pb-1 text-xs text-ink-3">{note}</p>}
      {children}
    </section>
  );
}

/** One insertable row: what it is called, what it is, what it held. */
function Row({
  name,
  detail,
  sample,
  description,
  title,
  onClick,
}: {
  name: string;
  detail?: string;
  sample?: string | null;
  description?: string | null;
  title: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className="touch-row flex w-full flex-wrap items-baseline gap-x-2 px-3 py-[7px] text-left hover:bg-surface-2"
    >
      <span className="min-w-0 truncate font-mono text-sm font-medium text-ink">{name}</span>
      {detail && <span className="shrink-0 text-xs text-ink-3">{detail}</span>}
      {/* `undefined` and a declared `null` are both "nothing yet", and neither
          earns a word — the same rule the insert menu's rows apply. */}
      {sample != null && sample !== '' && (
        <span className="ml-auto max-w-[45%] truncate font-mono text-xs text-ink-3">{sample}</span>
      )}
      {description && (
        <span className="w-full truncate text-xs text-ink-3" title={description}>
          {description}
        </span>
      )}
    </button>
  );
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="px-3 py-1 text-sm text-ink-3">{children}</p>;
}

/** The "and do it for all of them" row. A link-shaped control rather than a
 *  field row, because it inserts a block and not a reference. */
function SnippetRow({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="touch-row flex w-full items-center gap-1.5 px-3 py-[7px] text-left text-xs font-semibold text-brand-ink hover:bg-surface-2"
    >
      <Repeat className="size-3.5 shrink-0" aria-hidden />
      <span className="min-w-0 flex-1 truncate">{children}</span>
      <ChevronRight className="size-3.5 shrink-0" aria-hidden />
    </button>
  );
}

export function DataReference({
  language,
  data,
  onInsert,
  onEditVariables,
  onAddInput,
  onWantData,
  className,
}: DataReferenceProps) {
  const [open, setOpen] = useState(false);
  const pick = (text: string) => {
    setOpen(false);
    onInsert(text);
  };

  return (
    <Popover
      open={open}
      onOpenChange={(next) => {
        if (next) onWantData?.();
        setOpen(next);
      }}
    >
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label="Insert data your code can read"
          title="Insert data your code can read — or type @ in the editor"
          className={cn(
            'touch-target inline-flex items-center rounded-sm px-1.5 py-0.5 text-xs font-semibold',
            open ? 'bg-brand-soft text-brand-ink' : 'text-ink-3 hover:bg-hover hover:text-ink-2',
            className,
          )}
        >
          Insert
        </button>
      </PopoverTrigger>
      <PopoverContent aria-label="Insert data your code can read" className="max-h-[420px] w-[340px] overflow-y-auto">
        <div className="py-1">
          <Group
            icon={Inbox}
            title={data.sourceName ?? 'Incoming items'}
            binding={itemAccessor('')}
            note={
              data.itemFields.length > 0 && !data.live
                ? `What ${data.sourceName ?? 'the step before this'} says it sends. Run the flow to see real values.`
                : undefined
            }
          >
            {data.itemFields.length === 0 ? (
              <Empty>
                {data.sourceName
                  ? `Nothing is known about ${data.sourceName}'s output yet. Run the flow, pin some data, or describe its shape.`
                  : 'Nothing is wired into this step yet, so it receives no items.'}
              </Empty>
            ) : (
              <>
                {data.itemFields.map((field) => (
                  <Row
                    key={field.path}
                    name={field.path}
                    detail={field.type}
                    sample={data.live ? field.sample : null}
                    title={`Insert ${itemAccessor(field.chain)}`}
                    onClick={() => pick(itemAccessor(field.chain))}
                  />
                ))}
                {/* Stated because `items[0]` is a trap dressed as a
                    convenience: it is right while you are writing and wrong on
                    the second item, and nothing fails to tell you so. */}
                <SnippetRow onClick={() => pick(itemLoopSnippet(language, data.itemFields[0]!.chain))}>
                  Loop over every item instead of just the first
                </SnippetRow>
              </>
            )}
          </Group>

          <Group
            icon={SlidersHorizontal}
            title="This step"
            binding="inputs"
            action={
              onAddInput ? (
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    onAddInput();
                  }}
                  className="shrink-0 text-xs font-semibold text-brand-ink hover:underline"
                >
                  + Add
                </button>
              ) : undefined
            }
          >
            {data.inputs.length === 0 ? (
              <Empty>
                A value this code names — a literal, or an expression that is not on the incoming
                item.
              </Empty>
            ) : (
              data.inputs.map((name) => (
                <Row
                  key={name}
                  name={name}
                  detail="input"
                  title={`Insert ${inputAccessor(name)}`}
                  onClick={() => pick(inputAccessor(name))}
                />
              ))
            )}
          </Group>

          <Group icon={Database} title="Flow" binding="variables">
            {data.variables.length === 0 ? (
              <Empty>
                This flow has no variables.{' '}
                {onEditVariables && (
                  <button
                    type="button"
                    onClick={() => {
                      setOpen(false);
                      onEditVariables();
                    }}
                    className="font-semibold text-brand-ink underline"
                  >
                    Add one in Flow settings
                  </button>
                )}
              </Empty>
            ) : (
              data.variables.map((spec) => (
                <Row
                  key={spec.name}
                  name={spec.name}
                  detail={spec.type}
                  sample={spec.default != null ? JSON.stringify(spec.default) : null}
                  description={spec.description}
                  title={`Insert ${variableAccessor(spec.name)}`}
                  onClick={() => pick(variableAccessor(spec.name))}
                />
              ))
            )}
          </Group>
        </div>
      </PopoverContent>
    </Popover>
  );
}
