import { encode } from 'uqr';

/** A QR code drawn as SVG, dark on white whatever the theme (scanners need
 *  the contrast). `label` names it for screen readers. */
export function QrCode({ value, label, size = 184 }: { value: string; label: string; size?: number }) {
  const { data } = encode(value, { border: 0, ecc: 'M' });
  const modules = data.length;
  const quiet = 4; // the quiet zone the QR spec asks for, in modules
  const span = modules + quiet * 2;
  const cells: string[] = [];
  data.forEach((row, y) =>
    row.forEach((dark, x) => {
      if (dark) cells.push(`M${x + quiet} ${y + quiet}h1v1h-1z`);
    }),
  );
  return (
    <svg
      role="img"
      aria-label={label}
      width={size}
      height={size}
      viewBox={`0 0 ${span} ${span}`}
      shapeRendering="crispEdges"
      className="rounded-sm"
    >
      <rect width={span} height={span} fill="#ffffff" />
      <path d={cells.join('')} fill="#000000" />
    </svg>
  );
}
