/**
 * B4 — the Composer's opening screen, grouped and derived.
 *
 * The flat list it replaces had one failure: it said the same two things to
 * someone staring at an empty canvas and to someone staring at a twelve-step
 * pipeline, and only the first of those people was being helped. A starter is
 * worth its space when it is *about this flow*.
 *
 * Three groups, in the order they are useful:
 *
 * - **Start something** — full-flow generation. Only on a flow that has not
 *   started, because "Build a flow that fetches an RSS feed…" offered over
 *   somebody's finished pipeline is an invitation to bury it.
 * - **Change this flow** — read off the graph. If nothing handles failure, the
 *   first thing offered is error handling; if the only way to start it is by
 *   hand, a schedule.
 * - **Understand it** — the group that gets forgotten and the one users reach
 *   for. These produce a prose answer and no build card, which is not something
 *   the panel enforces: an explanation turn makes no edits, so there is nothing
 *   to propose. What the panel *does* do is stop appending "I did not change
 *   anything." underneath an answer that changed nothing on purpose — see
 *   `ComposerChatPanel`.
 *
 * **A group with nothing true to say is not rendered.** The plan called for
 * three groups; three headings, two of them over suggestions that do not apply,
 * is the flat list with more chrome.
 */

import {
  BookOpen,
  Clock,
  GitBranch,
  HelpCircle,
  Rss,
  ShieldAlert,
  Users,
  Wrench,
  type LucideIcon,
} from 'lucide-react';

import type { FlowDefinition } from '../types';

export interface ComposerStarter {
  text: string;
  icon: LucideIcon;
  tint: string;
}

export interface StarterGroup {
  title: string;
  items: ComposerStarter[];
}

const MANUAL_TRIGGER = 'tamtree.manual_trigger';
const CODE = 'tamtree.code';
const BRANCHING = new Set(['tamtree.if', 'tamtree.switch']);

/* The icon's ink, and only its ink. These used to carry a filled `-soft` wash
   as well, which put four saturated chips down the quietest surface in the
   editor — the opening screen of a panel whose whole job is to be read. The
   distinction each colour draws is real (error handling is not a question, a
   schedule is not a branch) and it survives at glyph weight; the filled tile
   was volume, not information. The tile is neutral now, and the only colour a
   starter row takes is the Composer's own violet, on hover. */
const BRAND = 'text-brand-ink';
const DANGER = 'text-danger-ink';
const RUNNING = 'text-running-ink';
const GOOD = 'text-good-ink';

/**
 * A flow nobody has started yet.
 *
 * One node, because that is what a new flow *is* — a bare Manual Trigger — and
 * asking whether each node is a trigger would need the manifests, which the
 * panel does not have and does not otherwise want.
 */
function unstarted(definition: FlowDefinition | null): boolean {
  return (definition?.nodes.length ?? 0) <= 1;
}

function pipelineGroups(definition: FlowDefinition | null): StarterGroup[] {
  if (unstarted(definition)) {
    return [
      {
        title: 'Start something',
        items: [
          {
            text: 'Build a flow that fetches an RSS feed and posts new items to Slack',
            icon: Rss,
            tint: BRAND,
          },
          {
            text: 'Build a flow that emails me a summary of new rows in a spreadsheet',
            icon: BookOpen,
            tint: RUNNING,
          },
        ],
      },
    ];
  }

  const nodes = definition?.nodes ?? [];
  const types = new Set(nodes.map((node) => node.type));
  const handlesFailure = (definition?.connections ?? []).some(
    (connection) => connection.from_port === 'error',
  );

  const change: ComposerStarter[] = [];
  if (!handlesFailure) {
    change.push({
      text: 'Add error handling that emails me when this flow fails',
      icon: ShieldAlert,
      tint: DANGER,
    });
  }
  if (types.has(MANUAL_TRIGGER)) {
    change.push({
      text: 'Run this on a schedule every weekday morning instead of by hand',
      icon: Clock,
      tint: RUNNING,
    });
  }
  // The fallback, and deliberately the *only* undirected suggestion here: a
  // flow that already handles failure and already has a real trigger is a flow
  // this module has nothing specific left to say about.
  if (change.length === 0) {
    change.push({
      text: 'Post a summary to Slack when this flow finishes',
      icon: Wrench,
      tint: BRAND,
    });
  }

  const understand: ComposerStarter[] = [
    { text: 'What does this flow do, end to end?', icon: HelpCircle, tint: GOOD },
  ];
  if (nodes.some((node) => BRANCHING.has(node.type))) {
    understand.push({
      text: 'Which steps run when the condition is false?',
      icon: GitBranch,
      tint: GOOD,
    });
  } else if (types.has(CODE)) {
    understand.push({
      text: 'Explain what the code step does, line by line',
      icon: BookOpen,
      tint: GOOD,
    });
  }

  return [
    { title: 'Change this flow', items: change },
    { title: 'Understand it', items: understand },
  ];
}

function crewGroups(definition: FlowDefinition | null): StarterGroup[] {
  if (unstarted(definition)) {
    return [
      {
        title: 'Start something',
        items: [
          {
            text: 'Add a researcher agent that looks things up before the writer replies',
            icon: Users,
            tint: RUNNING,
          },
          {
            text: 'Give the crew a tool for searching our knowledge base',
            icon: Wrench,
            tint: GOOD,
          },
        ],
      },
    ];
  }

  return [
    {
      title: 'Change this crew',
      items: [
        {
          text: 'Add a reviewer agent that checks the answer before it goes out',
          icon: Users,
          tint: RUNNING,
        },
        {
          text: 'Give the crew a tool for searching our knowledge base',
          icon: Wrench,
          tint: GOOD,
        },
      ],
    },
    {
      title: 'Understand it',
      items: [
        { text: 'Who does what in this crew?', icon: HelpCircle, tint: GOOD },
        {
          text: 'Which agent answers when nobody is named?',
          icon: BookOpen,
          tint: GOOD,
        },
      ],
    },
  ];
}

/** The starter groups for this flow, empty groups already dropped. */
export function starterGroups(
  flowType: 'pipeline' | 'crew',
  definition: FlowDefinition | null,
): StarterGroup[] {
  const groups = flowType === 'crew' ? crewGroups(definition) : pipelineGroups(definition);
  return groups.filter((group) => group.items.length > 0);
}
