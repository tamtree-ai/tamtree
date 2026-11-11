/**
 * The route map the sidebar is built from — and the one the page hero reads.
 *
 * It used to live inside `AppShell`, which was fine while the rail was the only
 * thing that knew a destination had an icon. A listing's hero draws that same
 * icon beside its title now, and a second copy of this list is a copy that goes
 * stale the first time a section is renamed or moved — so the list moved out
 * here, to a module that imports no page or component and can be read by both.
 *
 * `NAV_GROUPS` is the editor's own list. `navGroups()` is what gets drawn: the
 * same list plus whatever an editor extension registered (`ext/registry`).
 */

import {
  BookOpen,
  Bot,
  Boxes,
  Brain,
  Cpu,
  Gauge,
  GitBranch,
  Home,
  Images,
  KeyRound,
  Layers,
  LayoutTemplate,
  Lightbulb,
  ListChecks,
  MessageCircle,
  MessageSquareHeart,
  ShieldCheck,
  Sparkles,
  Theater,
  Wrench,
  type LucideIcon,
} from 'lucide-react';

import { extensionNav } from '../ext/registry';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /**
   * Paths that live under `to` but belong to another nav entry — NavLink
   * matches by prefix, so `/settings` would otherwise light up alongside
   * `/settings/observability`. Same precedence `crumbFor` applies.
   */
  excludes?: string[];
}

export interface NavGroup {
  label: string;
  /**
   * Foldable, and folded on a first visit. Quality and Connect are
   * set-up-once surfaces — the rail's twenty destinations are easier to read
   * when the two you are not working in are one line each — and `lib/nav-groups`
   * remembers what you fold from then on.
   *
   * Overview and Build are deliberately **not** foldable: they are where the
   * work is, they are open every session, and a control whose only use is to
   * hide what you need is a control that gets pressed once by accident. No
   * toggle, no chevron, no remembered state.
   */
  collapsible?: boolean;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Home', icon: Home },
      { to: '/runs', label: 'Runs', icon: Gauge },
    ],
  },
  {
    label: 'Build',
    items: [
      { to: '/flows', label: 'Workflows', icon: GitBranch },
      { to: '/templates', label: 'Templates', icon: LayoutTemplate },
      { to: '/agents', label: 'Agents', icon: Bot },
      { to: '/skills', label: 'Skills', icon: Sparkles },
      { to: '/knowledge', label: 'Knowledge', icon: BookOpen },
      { to: '/assets', label: 'Assets', icon: Images },
      // Trust belongs with the things you build: the policies and guardrails a
      // workflow runs under are authored alongside it, not reviewed after it.
      { to: '/trust', label: 'Trust', icon: ShieldCheck },
    ],
  },
  {
    /* What the workspace reaches out to. Credentials and widgets moved to
       Advanced: one is a store you fill when a tool asks for it, the other is a
       surface you publish once. */
    label: 'Connect',
    collapsible: true,
    items: [
      { to: '/tools', label: 'Tools & MCP', icon: Wrench },
      { to: '/extensions', label: 'Extensions', icon: Boxes },
      { to: '/models', label: 'Models', icon: Cpu },
      { to: '/model-collections', label: 'Model collections', icon: Layers },
    ],
  },
  {
    /* The parts most workspaces never touch: a persona and a memory store are
       for the second or third thing you build, an eval suite is for the one you
       have decided to keep, and credentials and widgets are set once and left
       alone. Folded by default for that reason. */
    label: 'Advanced',
    collapsible: true,
    items: [
      { to: '/personas', label: 'Personas', icon: Theater },
      { to: '/memories', label: 'Memory', icon: Brain },
      { to: '/evals', label: 'Evaluations', icon: ListChecks },
      { to: '/credentials', label: 'Credentials', icon: KeyRound },
      { to: '/widgets', label: 'Widgets', icon: MessageCircle },
    ],
  },
  {
    label: 'Quality',
    collapsible: true,
    items: [
      { to: '/feedback', label: 'Feedback', icon: MessageSquareHeart },
      { to: '/proposals', label: 'Suggested fixes', icon: Lightbulb },
    ],
  },
];

/** The editor's groups with every registered item added: into the group it
 *  names, or into a new group after the editor's own. */
export function navGroups(): NavGroup[] {
  const added = extensionNav();
  if (added.length === 0) return NAV_GROUPS;
  const groups = NAV_GROUPS.map((group) => ({ ...group, items: [...group.items] }));
  for (const { group, item } of added) {
    const existing = groups.find((candidate) => candidate.label === group);
    if (existing) existing.items.push(item);
    else groups.push({ label: group, items: [item] });
  }
  return groups;
}

export function matchesPath(pathname: string, path: string): boolean {
  return pathname === path || pathname.startsWith(`${path}/`);
}

/**
 * Active state is computed here rather than left to NavLink so `excludes` can
 * veto it — NavLink's own `isActive` (and the `aria-current` it sets) is
 * prefix-only, with no way to carve a nested route back out.
 */
export function isItemActive(pathname: string, item: NavItem): boolean {
  return (
    matchesPath(pathname, item.to) &&
    !(item.excludes ?? []).some((path) => matchesPath(pathname, path))
  );
}

/**
 * The icon of the nav destination a page **is**, or null.
 *
 * Exact match, where `isItemActive` matches by prefix, and the difference is
 * the point: `/agents` is the Agents destination and wears its icon in the
 * hero, while `/agents/:id` is one record inside it and wears that record's
 * own `IdentityTile` instead. A detail page is not a second copy of the
 * listing, and two identical Bot tiles one click apart would say it is.
 */
export function navIconFor(pathname: string): LucideIcon | null {
  const at = pathname.replace(/\/+$/, '') || '/';
  for (const group of navGroups()) {
    for (const item of group.items) {
      if (item.to === at) return item.icon;
    }
  }
  return null;
}
