/** Shared input styling for param-panel controls (extracted from ParamPanel so
 *  sibling controls like ModelPickerControl reuse it without a cycle). */
export const CONTROL_CLASS =
  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand';

/** Render a param value as editable text: strings verbatim (an `{{ }}`
 *  expression is a string), `null`/`undefined` as empty, anything else as
 *  pretty JSON. Shared by the param-panel text controls. */
export function toText(value: unknown): string {
  if (value == null) return '';
  if (typeof value === 'string') return value;
  return JSON.stringify(value, null, 2);
}
