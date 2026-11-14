import { Copy } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { Button } from './button';

export interface CopyButtonProps {
  label: string;
  /** What to copy, or how to work it out at the moment of the click (a tab's
   *  text, a link built from the current URL). */
  value: string | (() => string);
  /** Instead of the copy glyph — a link icon for "copy a link". */
  icon?: ReactNode;
  title?: string;
}

/** Copy, and say so. The confirmation is the label itself for a moment — a
 *  toast for two words of clipboard text is a notification about nothing. */
export function CopyButton({ label, value, icon, title }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="ghost"
      size="sm"
      title={title}
      icon={icon ?? <Copy className="h-4 w-4" aria-hidden />}
      onClick={() => {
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
      }}
    >
      {copied ? 'Copied' : label}
    </Button>
  );
}
