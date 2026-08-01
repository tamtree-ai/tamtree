/**
 * Pure parsing of a tool's JSON-schema `input_schema` into a flat list of
 * properties (P-TOOLS.2) — read defensively, since schemas come from
 * arbitrary MCP servers and nothing about their shape is guaranteed.
 */

export interface SchemaProp {
  name: string;
  type: string;
  description: string;
  required: boolean;
}

export function readSchemaProps(schema: Record<string, unknown>): SchemaProp[] {
  const properties = schema.properties;
  if (properties === null || typeof properties !== 'object') return [];
  const required = Array.isArray(schema.required) ? (schema.required as unknown[]) : [];
  return Object.entries(properties as Record<string, unknown>).map(([name, raw]) => {
    const prop = (raw ?? {}) as { type?: unknown; description?: unknown };
    return {
      name,
      type: typeof prop.type === 'string' ? prop.type : 'any',
      description: typeof prop.description === 'string' ? prop.description : '',
      required: required.includes(name),
    };
  });
}
