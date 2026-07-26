import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router';

import { AuthLayout } from '../components/AuthLayout';
import { Button } from '../components/ui/button';
import { Card } from '../components/ui/card';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { useSessionActions } from '../lib/session';
import { authErrorMessage } from './RegisterPage';

export function LoginPage() {
  const { login } = useSessionActions();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const inviteToken = searchParams.get('invite') ?? '';
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password, inviteToken || undefined);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from ?? '/dashboard', { replace: true });
    } catch (cause) {
      setError(authErrorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="font-display text-[28px] font-bold tracking-[-.01em] text-ink">Welcome back</h1>
      <p className="mt-[5px] mb-6 text-[12.5px] text-ink-3">
        {inviteToken
          ? 'Sign in to add this account to the workspace you were invited to.'
          : 'Sign in to your workspace to continue.'}
      </p>
      {inviteToken && (
        <p className="mb-4 rounded-sm bg-brand-soft px-3 py-2 text-[13px] text-brand-ink">
          You’re joining an existing workspace — signing in adds this account to it.
        </p>
      )}
      <Card className="p-4.5">
        <form className="space-y-4" onSubmit={onSubmit}>
          <div>
            <Label className="mb-[5px] block" htmlFor="email">
              Email
            </Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="you@company.com"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <div>
            <Label className="mb-[5px] block" htmlFor="password">
              Password
            </Label>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          {error && (
            <p className="rounded-sm bg-critical-soft px-3 py-2 text-[13px] text-critical-ink">
              {error}
            </p>
          )}
          <Button type="submit" className="mt-1 w-full" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>
      </Card>
      <p className="mt-[18px] text-center text-[12.5px] text-ink-3">
        New here?{' '}
        <Link to="/register" className="font-medium text-brand-ink hover:underline">
          Create your workspace
        </Link>
      </p>
    </AuthLayout>
  );
}
