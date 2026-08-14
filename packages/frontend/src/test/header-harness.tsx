/**
 * The shell header, as much of it as a page test needs.
 *
 * A page under test is mounted without `AppShell`, so `usePageHeader` has no
 * provider and the title, the back link and the primary a page hands up simply
 * vanish. Ten test files each mirrored enough of the shell to see them, in
 * three different shapes — two rendering an `<h1>` where the real shell renders
 * a breadcrumb, which is exactly the difference the "exactly one `<h1>`" rule
 * turns on. A harness that disagrees with the shell tests the harness.
 *
 * So this mirrors `AppShell`'s three branches rather than any one page's needs:
 * `back` wins and renders the breadcrumb, otherwise a set header renders the
 * `<h1>`, otherwise nothing. `LeaveGuardContext` is wired too, so a dirty-form
 * guard fires on the parent crumbs here the way it does in the app.
 */

import { useRef, useState, type MouseEvent, type ReactNode } from 'react';
import { Link } from 'react-router';

import { LeaveGuardContext, PageHeaderContext, parentCrumbs } from '../layouts/AppShell';

interface HarnessHeader {
  title: string;
  action?: ReactNode;
  back?: string;
}

export function HeaderHarness({ children }: { children: ReactNode }) {
  const [header, setHeader] = useState<HarnessHeader | null>(null);
  const leaveGuardRef = useRef<((event: MouseEvent) => void) | null>(null);
  const setLeaveGuard = (guard: ((event: MouseEvent) => void) | null) => {
    leaveGuardRef.current = guard;
  };

  return (
    <PageHeaderContext.Provider value={setHeader}>
      <LeaveGuardContext.Provider value={setLeaveGuard}>
        <header>
          {/* Same order as AppShell: a `back` route makes the bar a breadcrumb
              — parent crumb linked, this page plain — so the page's own <h1>
              stays the only one. */}
          {header?.back ? (
            <nav aria-label="Breadcrumb">
              {parentCrumbs(header.back).map((crumb) => (
                <Link
                  key={crumb.to}
                  to={crumb.to}
                  onClick={(event) => leaveGuardRef.current?.(event)}
                >
                  {crumb.label}
                </Link>
              ))}
              <b>{header.title}</b>
            </nav>
          ) : (
            header && <h1>{header.title}</h1>
          )}
          {header?.action}
        </header>
        {children}
      </LeaveGuardContext.Provider>
    </PageHeaderContext.Provider>
  );
}
