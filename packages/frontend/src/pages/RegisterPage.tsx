import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { AuthLayout } from '../components/AuthLayout';
import { Button } from '../components/ui/button';
import { Card } from '../components/ui/card';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { ApiError } from '../lib/api';
import { useSessionActions } from '../lib/session';

/** Turn an auth failure into plain-language copy, calling out spent invites. */
export function authErrorMessage(cause: unknown): string {
  if (cause instanceof ApiError && cause.code === 'invite_invalid') {
    return 'That invite link is invalid, expired, or already used — ask whoever invited you for a fresh one.';
  }
  if (cause instanceof ApiError && cause.status !== 500) return cause.message;
  return 'Something went wrong — please try again.';
}

export function RegisterPage() {
  const { register } = useSessionActions();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const inviteToken = searchParams.get('invite') ?? '';
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(name, email, password, inviteToken || undefined);
      navigate('/dashboard', { replace: true });
    } catch (cause) {
      setError(authErrorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="font-display text-[28px] font-bold tracking-[-.01em] text-ink">
        {inviteToken ? 'Accept your invite' : 'Create your workspace'}
      </h1>
      <p className="mt-[5px] mb-6 text-[12.5px] text-ink-3">
        {inviteToken
          ? 'Create your account to join the workspace you were invited to.'
          : 'One account, your own workspace — ready in seconds.'}
      </p>
      {inviteToken && (
        <p className="mb-4 rounded-sm bg-brand-soft px-3 py-2 text-[13px] text-brand-ink">
          You’re joining an existing workspace — your account is added once you finish signing up.
        </p>
      )}
      <Card className="p-4.5">
        <form className="space-y-4" onSubmit={onSubmit}>
          <div>
            <Label className="mb-[5px] block" htmlFor="name">
              Name
            </Label>
            <Input
              id="name"
              autoComplete="name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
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
              autoComplete="new-password"
              required
              minLength={10}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="mt-[5px] text-[12.5px] text-ink-3">At least 10 characters.</p>
          </div>
          {error && (
            <p className="rounded-sm bg-critical-soft px-3 py-2 text-[13px] text-critical-ink">
              {error}
            </p>
          )}
          <Button type="submit" className="mt-1 w-full" disabled={busy}>
            {busy ? 'Creating…' : 'Create account'}
          </Button>
        </form>
      </Card>
      <p className="mt-[18px] text-center text-[12.5px] text-ink-3">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-brand-ink hover:underline">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
