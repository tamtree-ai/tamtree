import { Check, Copy } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { Button } from './button';
import { Tooltip } from './tooltip';

export interface CopyButtonProps {
  label: string;
  /** What to copy, or how to work it out at the moment of the click (a tab's
   *  text, a link built from the current URL). */
  value: string | (() => string);
  /** Instead of the copy glyph — a link icon for "copy a link". */
  icon?: ReactNode;
  title?: string;
  /** The glyph alone, with `label` as its tooltip and accessible name. For a
   *  row of facts with no room for a word, such as a run hero's meta line. */
  iconOnly?: boolean;
}

/** Copy, and say so. The confirmation is the label itself for a moment — a
 *  toast for two words of clipboard text is a notification about nothing. */
export function CopyButton({ label, value, icon, title, iconOnly }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    const text = typeof value === 'function' ? value() : value;
    void navigator.clipboard?.writeText(text).then(
      () => {
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1500);
      },
      () => {
        // Clipboard denied or unavailable: the button stays as it was
        // rather than claiming a copy that did not happen.
      },
    );
  };
  if (iconOnly) {
    /* Without a label to swap, the glyph says it: a tick for the same moment. */
    const said = copied ? 'Copied' : label;
    return (
      <Tooltip content={said}>
        <Button variant="icon" size="sm" className="h-5 w-5" aria-label={said} onClick={copy}>
          {copied ? (
            <Check className="h-3.5 w-3.5" aria-hidden />
          ) : (
            (icon ?? <Copy className="h-3.5 w-3.5" aria-hidden />)
          )}
        </Button>
      </Tooltip>
    );
  }
  return (
    <Button
      variant="ghost"
      size="sm"
      title={title}
      icon={icon ?? <Copy className="h-4 w-4" aria-hidden />}
      onClick={copy}
    >
      {copied ? 'Copied' : label}
    </Button>
  );
}
