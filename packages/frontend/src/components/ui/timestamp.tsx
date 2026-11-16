/**
 * A moment, shown the short way ("Today 6:42 PM") with the whole of it on
 * hover: the full date, the time, and the timezone's name. Times follow the
 * timezone on the reader's account (user-profile), so two people can read the
 * same row differently; the tooltip is what makes a shared screenshot
 * unambiguous.
 */

import { formatFullMoment, formatTimestamp } from '../../lib/format';

export interface TimestampProps {
  /** ISO 8601. */
  iso: string;
  className?: string;
}

export function Timestamp({ iso, className }: TimestampProps) {
  const short = formatTimestamp(iso);
  return (
    <time dateTime={iso} title={formatFullMoment(iso)} className={className}>
      {short}
    </time>
  );
}
