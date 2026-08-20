/**
 * C6 — which cards a step's fields go in, by step type.
 *
 * ## The rule this appears to break, and does not
 *
 * `param-groups.ts` refuses per-node knowledge on purpose: "a hand-maintained
 * list of important fields for `tamtree.http_request` would be wrong the day
 * someone adds a param". That argument is right, and it is about a *split* —
 * setup vs advanced — where being wrong means a field lands in the wrong half
 * and is hard to find.
 *
 * This is a different job. Grouping the Code step's seven params into
 * Code / Inputs / Packages / Limits & access is knowledge about *this*
 * step that nothing in the manifest carries, and the fallback for a step with
 * no entry is not "sorted badly" but "exactly what it renders today". Two
 * properties keep the earlier argument satisfied:
 *
 * - **Total.** A field no card names still renders — in the trailing group,
 *   never dropped. A param added to a node tomorrow appears tomorrow, in the
 *   same place it appears now, without anyone touching this file.
 * - **Opt-in.** A type with no entry is untouched. Every plugin node, and every
 *   node nobody thought about, keeps today's layout exactly.
 *
 * The setup/advanced split still runs first and is untouched; this only decides
 * how what survives it is *grouped*, and grouping never moves a field across
 * that boundary.
 */

import {
  Braces,
  Code2,
  FileText,
  GitBranch,
  Inbox,
  Mail,
  Package,
  ShieldCheck,
  Shuffle,
  SlidersHorizontal,
  type LucideIcon,
} from 'lucide-react';

import type { ParamField } from '../types';
import { inputAccessor } from './code-accessors';

/** A data card the panel renders itself, rather than a group of fields. Named
 *  here so the inventory decides the *order* of everything on screen — a card
 *  the panel drops in afterwards would always be last, whether or not that is
 *  where it belongs. */
export type CardExtra = 'branches' | 'merge-inputs';

export interface CardSpec {
  title: string;
  icon: LucideIcon;
  /** One line under the title. Say when this matters, not what it is. */
  description?: string;
  /** Param names this card claims, in render order. Empty for an `extra`. */
  fields?: string[];
  /** A card whose content the panel supplies (a run's real numbers, not
   *  fields). */
  extra?: CardExtra;
  /** Closed until asked for — for a card that is real but rarely the reason
   *  you opened the step. */
  collapsible?: boolean;
}

/**
 * The inventory. Order here is the order on screen.
 *
 * Every entry answers "what is this step *for*", in that step's own words —
 * an If step is a condition and two branches, not "one string param".
 */
export const CARD_INVENTORY: Record<string, CardSpec[]> = {
  'tamtree.code': [
    { title: 'Code', icon: Code2, fields: ['language', 'code'] },
    {
      /* **"Inputs", not "Input data".** The Code step had three visible labels
         with "input" in them — this card, the Input card above it, and the
         workspace's Input pane — naming three different things: values you
         configure here, the items arriving from the step before, and a view of
         those items. The binding is called `inputs`, so the card is too, and
         the incoming items keep the word "input" for themselves. */
      title: 'Inputs',
      icon: SlidersHorizontal,
      /* The accessor rather than the bare binding name, and spelled by the
         same function that inserts it: an author who reads `inputs` still has
         to guess the subscript, and `inputs.name` is the guess they make. */
      description: `Values your code reads as ${inputAccessor('name')}.`,
      fields: ['input_data'],
    },
    { title: 'Packages', icon: Package, fields: ['packages'], collapsible: true },
    {
      title: 'Limits & access',
      icon: ShieldCheck,
      description: 'How long it may run, and what it may reach.',
      fields: ['timeout_s', 'network', 'network_hosts', 'materialize_binaries'],
      collapsible: true,
    },
  ],
  'tamtree.if': [
    {
      title: 'Condition',
      icon: GitBranch,
      description: 'True sends the item down the true branch, false down the other.',
      fields: ['condition'],
    },
    { title: 'Branches', icon: Shuffle, extra: 'branches' },
  ],
  'tamtree.switch': [
    { title: 'Condition', icon: GitBranch, fields: ['value', 'cases'] },
    { title: 'Branches', icon: Shuffle, extra: 'branches' },
  ],
  'tamtree.filter': [
    {
      title: 'Condition',
      icon: GitBranch,
      description: 'Items whose condition is true are kept; the rest stop here.',
      fields: ['condition'],
    },
  ],
  'tamtree.set': [
    { title: 'Fields to set', icon: Braces, fields: ['fields'] },
    { title: 'Everything else', icon: SlidersHorizontal, fields: ['keep_only_set'] },
  ],
  'tamtree.merge': [
    { title: 'How to merge', icon: Shuffle, fields: ['mode'] },
    { title: 'Inputs', icon: Inbox, extra: 'merge-inputs' },
  ],
  'tamtree.gmail_send': [
    { title: 'Config', icon: Mail, fields: ['to', 'subject'] },
    { title: 'Body', icon: FileText, fields: ['body'] },
  ],
};

export interface PlannedCard {
  spec: CardSpec;
  /** The fields this card holds, in the inventory's order. Empty for an
   *  `extra`. */
  fields: ParamField[];
}

export interface CardPlan {
  cards: PlannedCard[];
  /** Fields no card claimed, in their original order — rendered exactly the
   *  way the panel renders them today. */
  rest: ParamField[];
}

/**
 * Group one step's setup fields into its cards.
 *
 * Three rules, and each is a way of refusing to lose a field:
 *
 * - A type with no entry gets no cards, and everything is `rest`.
 * - A card naming a field that is not here (hidden by `display_options`, or
 *   removed from the manifest since) is not rendered at all. An empty card is
 *   a heading over nothing, which reads as a section that failed to load.
 * - A field no card names is `rest`, never dropped.
 */
export function planCards(manifestName: string, fields: ParamField[]): CardPlan {
  const specs = CARD_INVENTORY[manifestName];
  if (!specs) return { cards: [], rest: fields };

  const byName = new Map(fields.map((field) => [field.name, field]));
  const claimed = new Set<string>();
  const cards: PlannedCard[] = [];

  for (const spec of specs) {
    if (spec.extra) {
      cards.push({ spec, fields: [] });
      continue;
    }
    const held = (spec.fields ?? []).flatMap((name) => {
      const field = byName.get(name);
      return field ? [field] : [];
    });
    if (held.length === 0) continue;
    held.forEach((field) => claimed.add(field.name));
    cards.push({ spec, fields: held });
  }

  return { cards, rest: fields.filter((field) => !claimed.has(field.name)) };
}
