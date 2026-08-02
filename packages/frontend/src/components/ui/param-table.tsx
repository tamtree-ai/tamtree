/**
 * ParamTable — name (mono) · type · `required` · description for a tool's
 * JSON-schema parameters (P-TOOLS.2). Shared by the tool detail drawer's
 * read-only view and the MCP server detail page's expandable tool rows.
 */

import { readSchemaProps } from '../../lib/tool-schema';
import { Badge } from './badge';

export function ParamTable({ schema }: { schema: Record<string, unknown> }) {
  const props = readSchemaProps(schema);

  if (props.length === 0) {
    return (
      <p className="text-[13px] text-ink-3">
        No parameters described. Agents call this tool with a free-form input.
      </p>
    );
  }

  return (
    <ul className="divide-y divide-hairline border-t border-hairline">
      {props.map((prop) => (
        <li key={prop.name} className="py-2">
          <div className="flex items-center gap-2">
            <code className="font-mono text-[13px] text-ink">{prop.name}</code>
            <span className="text-[11px] text-ink-3">{prop.type}</span>
            {prop.required && <Badge tone="neutral">required</Badge>}
          </div>
          {prop.description && <p className="mt-0.5 text-[12px] text-ink-3">{prop.description}</p>}
        </li>
      ))}
    </ul>
  );
}
