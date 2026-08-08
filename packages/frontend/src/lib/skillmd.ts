/**
 * SKILL.md in the browser — a TS mirror of `tamtree_ai/skillmd.py` (D-SK5).
 *
 * The document is frontmatter (`name`, `description`) plus a markdown body,
 * and the *whole* document is what `skill_versions.content_md` stores. The
 * editor shows the three parts as three controls, so it needs the same parse
 * the server does, and a compose that the server's parse accepts back.
 *
 * **Parsing is a faithful mirror; composing is deliberately lossy, and the
 * editor is what makes that safe (IS8).** The Python parser strips the body,
 * ignores unknown frontmatter keys and drops comments — so
 * `compose(parse(raw))` is *not* `raw` for a document carrying any of those.
 * The round-trip law is therefore not "compose after parse is identity"; it is
 * **`skillDraftDirty` says nothing changed ⇒ save the original string
 * untouched**. `composeSkillMarkdown` is only ever reached once the user has
 * actually edited a field, and only then may unknown keys be dropped.
 * `skillContentToSave` is that rule in one place, and the fixture tests pin it.
 */

export interface ParsedSkill {
  name: string;
  description: string;
  body: string;
}

export class SkillMarkdownError extends Error {}

const DELIMITER = '---';
const KEY_VALUE = /^([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(.*)$/;

/**
 * Mirrors `NAME_MAX_LENGTH` in `tamtree_ai/skillmd.py`. Without it here the
 * editable Name field and the paste-import tab both let a name through that the
 * server refuses, and the refusal arrives as a failed save rather than as the
 * field telling the user before they commit to it.
 */
export const NAME_MAX_LENGTH = 200;

/**
 * Python's `str.splitlines()` for the line endings that reach us. The
 * difference from `split('\n')` is load-bearing: `"a\n".splitlines()` is
 * `['a']`, not `['a', '']`, and the body join below would otherwise gain a
 * trailing blank line the server never sees.
 */
function splitLines(value: string): string[] {
  if (value === '') return [];
  const lines = value.split(/\r\n|\r|\n/);
  if (lines[lines.length - 1] === '') lines.pop();
  return lines;
}

/** One matching pair of surrounding quotes, exactly as the Python side. */
function unquote(value: string): string {
  const trimmed = value.trim();
  if (
    trimmed.length >= 2 &&
    trimmed[0] === trimmed[trimmed.length - 1] &&
    (trimmed[0] === "'" || trimmed[0] === '"')
  ) {
    return trimmed.slice(1, -1);
  }
  return trimmed;
}

/** Parse one SKILL.md document. Throws `SkillMarkdownError` with the same
 *  messages the server raises, so the UI can show one wording either side. */
export function parseSkillMarkdown(contentMd: string): ParsedSkill {
  const lines = splitLines(contentMd);
  if (lines.length === 0 || lines[0].trim() !== DELIMITER) {
    throw new SkillMarkdownError(
      "SKILL.md must start with a '---' frontmatter block declaring 'name'",
    );
  }
  const fields = new Map<string, string>();
  let bodyStart: number | null = null;
  for (let index = 1; index < lines.length; index += 1) {
    const line = lines[index];
    if (line.trim() === DELIMITER) {
      bodyStart = index + 1;
      break;
    }
    // Blank lines and `#` comments are skipped, never parsed as pairs.
    if (line.trim() === '' || line.trimStart().startsWith('#')) continue;
    const match = KEY_VALUE.exec(line.trim());
    if (match === null) {
      throw new SkillMarkdownError(
        `frontmatter line ${index + 1} is not a 'key: value' pair`,
      );
    }
    fields.set(match[1].toLowerCase(), unquote(match[2]));
  }
  if (bodyStart === null) {
    throw new SkillMarkdownError("frontmatter block is not terminated by '---'");
  }
  const name = (fields.get('name') ?? '').trim();
  if (!name) {
    throw new SkillMarkdownError("frontmatter must declare a non-empty 'name'");
  }
  if (name.length > NAME_MAX_LENGTH) {
    throw new SkillMarkdownError(
      `'name' is ${name.length} characters; the limit is ${NAME_MAX_LENGTH}`,
    );
  }
  return {
    name,
    description: (fields.get('description') ?? '').trim(),
    body: lines.slice(bodyStart).join('\n').trim(),
  };
}

/**
 * A frontmatter scalar that survives the parser. Values are single-line by
 * construction (they come from `<Input>`s), but a value that itself opens and
 * closes with matching quotes would be *unquoted* on the way back in — so it
 * gets wrapped in the other quote character, which the parser then strips to
 * give the original back.
 */
function composeValue(value: string): string {
  const oneLine = value.replace(/[\r\n]+/g, ' ').trim();
  const first = oneLine[0];
  if (
    oneLine.length >= 2 &&
    first === oneLine[oneLine.length - 1] &&
    (first === '"' || first === "'")
  ) {
    return first === '"' ? `'${oneLine}'` : `"${oneLine}"`;
  }
  return oneLine;
}

/** The three fields back into one document. Emits the canonical shape — the
 *  same one the create scaffold and the generator prompt use. */
export function composeSkillMarkdown({ name, description, body }: ParsedSkill): string {
  const head = [
    DELIMITER,
    `name: ${composeValue(name)}`,
    `description: ${composeValue(description)}`,
    DELIMITER,
  ].join('\n');
  const trimmedBody = body.trim();
  return trimmedBody ? `${head}\n\n${trimmedBody}\n` : `${head}\n`;
}

export function skillDraftEquals(a: ParsedSkill, b: ParsedSkill): boolean {
  return a.name === b.name && a.description === b.description && a.body === b.body;
}

/**
 * Has the user actually changed anything? Compared against the *parse* of the
 * stored string rather than the string itself, so cosmetic differences the
 * parser normalizes away (a quoted value, a trailing blank line) do not read
 * as an edit and do not trigger a rewrite.
 */
export function skillDraftDirty(stored: string, draft: ParsedSkill): boolean {
  let parsed: ParsedSkill;
  try {
    parsed = parseSkillMarkdown(stored);
  } catch {
    // Unparseable stored content can only be left alone or replaced wholesale;
    // treat any draft over it as a change.
    return true;
  }
  return !skillDraftEquals(parsed, draft);
}

/**
 * IS8, in one function: what gets sent to the server. Untouched ⇒ the stored
 * string, byte for byte, frontmatter and all. Edited ⇒ the composed document,
 * which is where (and only where) unknown frontmatter keys are dropped.
 */
export function skillContentToSave(stored: string, draft: ParsedSkill): string {
  return skillDraftDirty(stored, draft) ? composeSkillMarkdown(draft) : stored;
}

/** The starting point for a hand-written skill. */
export function skillScaffold(name = '', description = ''): string {
  return composeSkillMarkdown({
    name,
    description,
    body: 'Write the instructions for the agent here.',
  });
}
