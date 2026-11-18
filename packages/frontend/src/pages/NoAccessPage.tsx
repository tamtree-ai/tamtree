/**
 * What a session sees when it holds nothing the Studio shows and no
 * extension gives it somewhere to land (ext-seams K7). A member stored with
 * the role `none` gets their access from an extension's policy; without one,
 * or without a grant from it, there is nothing here for them to open. Drawn
 * outside the Studio shell, so none of the Studio's navigation shows.
 */

import { Lock } from 'lucide-react';
import { useNavigate } from 'react-router';

import { Button, EmptyState } from '../components/ui';
import { useSession, useSessionActions } from '../lib/session';

export function NoAccessPage() {
  const { data: user } = useSession();
  const { logout } = useSessionActions();
  const navigate = useNavigate();
  return (
    <main className="flex min-h-screen items-center justify-center bg-page px-4">
      <EmptyState
        className="w-full max-w-md"
        variant="results"
        icon={Lock}
        title="You have no access to this workspace"
        detail={
          <>
            {user?.email ? `${user.email} is` : 'You are'} a member of this workspace, but
            nothing you have been given opens any of its pages. Ask a workspace admin if you
            think that’s wrong.
          </>
        }
        action={
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              void logout().then(() => navigate('/login'));
            }}
          >
            Sign out
          </Button>
        }
      />
    </main>
  );
}
