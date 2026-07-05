/**
 * WS5 studio chrome: warm-neutral sidebar with the route-map nav (grouping
 * mirrors the v2.0 design reference), topbar with workspace + user, content
 * outlet. Later routes (inbox, templates, credentials, widgets) join their
 * groups as their phases land (P4.6, P9.4, P3.1, P8).
 */

import {
  BookOpen,
  Bot,
  Boxes,
  Cpu,
  Gauge,
  GitBranch,
  Home,
  ListChecks,
  LogOut,
  Settings,
  Shield,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { NavLink, Outlet, useNavigate } from 'react-router';

import { cn } from '../lib/utils';
import { useSession, useSessionActions } from '../lib/session';

interface NavItem {
  to: string;
  label: string;
  icon: typeof Home;
}

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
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
      { to: '/agents', label: 'Agents', icon: Bot },
      { to: '/skills', label: 'Skills', icon: Sparkles },
      { to: '/knowledge', label: 'Knowledge', icon: BookOpen },
    ],
  },
  {
    label: 'Quality & safety',
    items: [
      { to: '/evals', label: 'Evaluations', icon: ListChecks },
      { to: '/guardrails', label: 'Guardrails', icon: Shield },
      { to: '/policies', label: 'Policies', icon: Boxes },
    ],
  },
  {
    label: 'Connect',
    items: [
      { to: '/tools', label: 'Tools & MCP', icon: Wrench },
      { to: '/models', label: 'Models', icon: Cpu },
    ],
  },
];

function SidebarLink({ item }: { item: NavItem }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-2.5 rounded-sm px-2.5 py-1.5 text-sm text-ink-2',
          'hover:bg-surface-2 hover:text-ink',
          isActive && 'bg-brand-soft font-medium text-brand-ink hover:bg-brand-soft',
        )
      }
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden />
      {item.label}
    </NavLink>
  );
}

export function AppShell() {
  const { data: user } = useSession();
  const { logout } = useSessionActions();
  const navigate = useNavigate();

  return (
    <div className="flex h-screen">
      <aside className="flex w-[236px] shrink-0 flex-col border-r border-hairline bg-surface">
        <div className="flex items-center gap-2 px-4 py-4">
          <span className="flex h-7 w-7 items-center justify-center rounded-sm bg-brand text-sm font-bold text-white">
            T
          </span>
          <span className="text-[15px] font-semibold text-ink">Tamtree</span>
        </div>
        <nav className="flex-1 space-y-4 overflow-y-auto px-2 pb-4" aria-label="Primary">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="px-2.5 pb-1 text-[11px] font-semibold tracking-wide text-ink-3 uppercase">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <SidebarLink key={item.to} item={item} />
                ))}
              </div>
            </div>
          ))}
        </nav>
        <div className="border-t border-hairline px-2 py-2">
          <SidebarLink item={{ to: '/settings', label: 'Settings', icon: Settings }} />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-13 shrink-0 items-center justify-between border-b border-hairline bg-surface px-5">
          <div className="text-sm text-ink-3">Workspace</div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-ink-2">{user?.email}</span>
            <button
              type="button"
              className="flex items-center gap-1.5 rounded-sm px-2 py-1 text-sm text-ink-2 hover:bg-surface-2 hover:text-ink"
              onClick={() => {
                void logout().then(() => navigate('/login'));
              }}
            >
              <LogOut className="h-4 w-4" aria-hidden />
              Sign out
            </button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
