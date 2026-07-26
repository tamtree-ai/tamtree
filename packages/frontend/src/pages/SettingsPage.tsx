/**
 * /settings — P9.3 workspace admin surface (WS5, demo/v2.0/settings.html).
 * Four tabs behind an admin+ gate: Workspace (rename), Members (roles, removal,
 * add-by-email, and invite links), API keys (mint/revoke `/v1` Bearer keys), and
 * the Audit log (keyset-paginated read). Privileged roles (admin/owner) are only
 * offered to an owner — the server enforces the same rule, this just hides it.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { fieldClass, Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Modal } from '../components/ui/modal';
import { ApiError } from '../lib/api';
import {
  clearCodeEgressPolicy,
  getCodeEgressPolicy,
  setCodeEgressPolicy,
} from '../lib/codeEgress';
import { formatTimestamp, relativeTime } from '../lib/format';
import {
  DEFAULT_KEY_SCOPES,
  KEY_SCOPES,
  SCOPE_LABELS,
  createKey,
  listKeys,
  revokeKey,
  type ApiKey,
  type ApiKeyCreated,
  type KeyScope,
} from '../lib/keys';
import { useSession, useSessionActions } from '../lib/session';
import {
  addMember,
  changeMemberRole,
  createInvite,
  getWorkspace,
  listAudit,
  listInvites,
  listMembers,
  removeMember,
  revokeInvite,
  updateWorkspace,
  type AuditEntry,
  type Invite,
  type InviteCreated,
  type Member,
  type Role,
} from '../lib/workspace';

type TabId = 'workspace' | 'members' | 'keys' | 'code' | 'audit';

const TABS: { id: TabId; label: string }[] = [
  { id: 'workspace', label: 'Workspace' },
  { id: 'members', label: 'Members' },
  { id: 'keys', label: 'API keys' },
  { id: 'code', label: 'Code security' },
  { id: 'audit', label: 'Audit log' },
];

const ROLE_LABELS: Record<Role, string> = {
  viewer: 'Viewer',
  editor: 'Editor',
  admin: 'Admin',
  owner: 'Owner',
};

/** Roles this session may assign: an admin stops at editor; only an owner
 *  may grant admin/owner. Mirrors the server's owner rule. */
function assignableRoles(isOwner: boolean): Role[] {
  return isOwner ? ['viewer', 'editor', 'admin', 'owner'] : ['viewer', 'editor'];
}

function errorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof ApiError && cause.status !== 500) return cause.message;
  return fallback;
}

async function copyToClipboard(value: string): Promise<void> {
  try {
    await navigator.clipboard?.writeText(value);
  } catch {
    // clipboard unavailable (insecure context / tests) — the value stays visible
  }
}

function Section({
  title,
  subtitle,
  action,
  children,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded border border-hairline bg-surface p-5 shadow-card">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold text-ink">{title}</h2>
          {subtitle && <p className="mt-1 text-sm text-ink-3">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

/** The copy-now-shown-once reveal used for both invite links and API keys. */
function SecretReveal({
  label,
  value,
  hint,
  onDismiss,
}: {
  label: string;
  value: string;
  hint: string;
  onDismiss: () => void;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="mt-4 rounded border border-good-ink/40 bg-good-soft/40 p-4">
      <p className="text-[13px] font-semibold text-ink">{label}</p>
      <p className="mt-0.5 text-[12.5px] text-ink-2">{hint}</p>
      <div className="mt-2 flex items-center gap-2">
        <code className="min-w-0 flex-1 truncate rounded border border-hairline-2 bg-surface px-2.5 py-1.5 font-mono text-[12.5px] text-ink">
          {value}
        </code>
        <Button
          type="button"
          variant="soft"
          size="sm"
          onClick={() => {
            void copyToClipboard(value).then(() => setCopied(true));
          }}
        >
          {copied ? 'Copied' : 'Copy'}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={onDismiss}>
          Done
        </Button>
      </div>
    </div>
  );
}

function RoleBadge({ role }: { role: Role }) {
  const tone =
    role === 'owner'
      ? 'bg-brand-soft text-brand-ink'
      : role === 'admin'
        ? 'bg-running-soft text-running-ink'
        : 'bg-neutral-soft text-ink-2';
  return (
    <span className={`rounded-full px-2 py-0.5 text-[12px] font-semibold ${tone}`}>
      {ROLE_LABELS[role]}
    </span>
  );
}

// -- Workspace tab ------------------------------------------------------------

function WorkspaceTab() {
  const queryClient = useQueryClient();
  const { data: me } = useSession();
  const workspace = useQuery({ queryKey: ['workspace'], queryFn: getWorkspace });
  const [name, setName] = useState('');
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (workspace.data && !dirty) setName(workspace.data.name);
  }, [workspace.data, dirty]);

  const save = useMutation({
    mutationFn: () => updateWorkspace({ name: name.trim() }),
    onSuccess: (updated) => {
      setDirty(false);
      queryClient.setQueryData(['workspace'], updated);
      void queryClient.invalidateQueries({ queryKey: ['session'] });
    },
  });

  if (workspace.isLoading) return <p className="text-sm text-ink-3">Loading…</p>;
  if (workspace.isError || !workspace.data)
    return <p className="text-sm text-critical-ink">Couldn’t load the workspace.</p>;

  const canSave = name.trim() !== '' && name.trim() !== workspace.data.name;

  return (
    <Section title="Workspace" subtitle="The name your team sees across Tamtree.">
      <form
        className="mt-4 max-w-md space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSave) save.mutate();
        }}
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="workspace-name">Name</Label>
          <Input
            id="workspace-name"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setDirty(true);
            }}
          />
        </div>
        {save.isError && (
          <p className="text-sm text-critical-ink">
            {errorMessage(save.error, 'Could not rename the workspace.')}
          </p>
        )}
        {save.isSuccess && !dirty && <p className="text-sm text-good-ink">Saved.</p>}
        <div className="flex justify-end">
          <Button type="submit" disabled={!canSave || save.isPending}>
            {save.isPending ? 'Saving…' : 'Save changes'}
          </Button>
        </div>
      </form>
      {me?.role === 'owner' && <DeleteWorkspaceZone name={workspace.data.name} />}
    </Section>
  );
}

/** WM9 danger zone — owner-only, type-the-name confirm, irreversible. */
function DeleteWorkspaceZone({ name }: { name: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-8 max-w-md rounded border border-critical-ink/30 bg-critical-soft/40 p-4">
      <div className="text-[13.5px] font-semibold text-ink">Delete this workspace</div>
      <p className="mt-1 text-[12.5px] text-ink-3">
        Permanently deletes all flows, runs, credentials and history. There is no export and no
        undo.
      </p>
      <div className="mt-3">
        <Button variant="danger" size="sm" onClick={() => setOpen(true)}>
          Delete workspace…
        </Button>
      </div>
      {open && <DeleteWorkspaceDialog name={name} onClose={() => setOpen(false)} />}
    </div>
  );
}

function DeleteWorkspaceDialog({ name, onClose }: { name: string; onClose: () => void }) {
  const { deleteWorkspace } = useSessionActions();
  const navigate = useNavigate();
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (confirm !== name) return;
    setBusy(true);
    setError(null);
    try {
      const hasRemaining = await deleteWorkspace(confirm);
      navigate(hasRemaining ? '/dashboard' : '/login');
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not delete the workspace.');
      setBusy(false);
    }
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Delete workspace"
      description="This permanently removes everything."
      maxWidth={480}
    >
      <form className="space-y-4" onSubmit={submit}>
        <p className="text-[13px] text-ink-2">
          This deletes all flows, runs, credentials and history — no export, no undo. Type{' '}
          <b className="text-ink">{name}</b> to confirm.
        </p>
        <input
          className={fieldClass}
          value={confirm}
          autoFocus
          placeholder={name}
          aria-label="Type the workspace name to confirm"
          onChange={(event) => setConfirm(event.target.value)}
        />
        {error && <p className="text-[13px] text-critical-ink">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" disabled={confirm !== name || busy}>
            {busy ? 'Deleting…' : 'Delete workspace'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

// -- Members tab --------------------------------------------------------------

function RoleSelect({
  value,
  roles,
  disabled,
  onChange,
  label,
}: {
  value: Role;
  roles: Role[];
  disabled?: boolean;
  onChange: (role: Role) => void;
  label: string;
}) {
  return (
    <select
      className={fieldClass}
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value as Role)}
    >
      {roles.map((role) => (
        <option key={role} value={role}>
          {ROLE_LABELS[role]}
        </option>
      ))}
    </select>
  );
}

function MembersList({ members, isOwner }: { members: Member[]; isOwner: boolean }) {
  const queryClient = useQueryClient();
  const { data: me } = useSession();
  const { leaveWorkspace } = useSessionActions();
  const navigate = useNavigate();
  const roles = assignableRoles(isOwner);
  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['members'] });

  const changeRole = useMutation({
    mutationFn: (vars: { userId: string; role: Role }) =>
      changeMemberRole(vars.userId, vars.role),
    onSuccess: invalidate,
  });
  const remove = useMutation({
    mutationFn: (userId: string) => removeMember(userId),
    onSuccess: invalidate,
  });
  const leave = useMutation({
    mutationFn: () => leaveWorkspace(),
    onSuccess: (hasRemaining) => navigate(hasRemaining ? '/dashboard' : '/login'),
  });

  return (
    <div className="mt-4 overflow-hidden rounded border border-hairline">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4 py-2.5 font-semibold">Person</th>
            <th className="px-4 py-2.5 font-semibold">Role</th>
            <th className="px-4 py-2.5 font-semibold">Joined</th>
            <th className="px-4 py-2.5" />
          </tr>
        </thead>
        <tbody>
          {members.map((member) => {
            const privileged = member.role === 'admin' || member.role === 'owner';
            const canManage = isOwner || !privileged;
            return (
              <tr key={member.user_id} className="border-b border-hairline last:border-b-0">
                <td className="px-4 py-3">
                  <div className="font-medium text-ink">{member.name || member.email}</div>
                  <div className="text-[12.5px] text-ink-3">{member.email}</div>
                </td>
                <td className="px-4 py-3">
                  {canManage ? (
                    <div className="max-w-[140px]">
                      <RoleSelect
                        label={`Role for ${member.email}`}
                        value={member.role}
                        roles={roles}
                        disabled={changeRole.isPending}
                        onChange={(role) =>
                          changeRole.mutate({ userId: member.user_id, role })
                        }
                      />
                    </div>
                  ) : (
                    <RoleBadge role={member.role} />
                  )}
                </td>
                <td className="px-4 py-3 text-ink-3">{relativeTime(member.created_at)}</td>
                <td className="px-4 py-3 text-right">
                  {member.user_id === me?.id ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={leave.isPending}
                      onClick={() => leave.mutate()}
                    >
                      {leave.isPending ? 'Leaving…' : 'Leave workspace'}
                    </Button>
                  ) : (
                    canManage && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={remove.isPending}
                        onClick={() => remove.mutate(member.user_id)}
                      >
                        Remove
                      </Button>
                    )
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {(changeRole.isError || remove.isError || leave.isError) && (
        <p className="border-t border-hairline px-4 py-2 text-[12.5px] text-critical-ink">
          {errorMessage(
            changeRole.error ?? remove.error ?? leave.error,
            'That change wasn’t allowed.',
          )}
        </p>
      )}
    </div>
  );
}

function AddMemberForm({ isOwner }: { isOwner: boolean }) {
  const queryClient = useQueryClient();
  const roles = assignableRoles(isOwner);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<Role>('editor');

  const add = useMutation({
    mutationFn: () => addMember({ email: email.trim(), role }),
    onSuccess: () => {
      setEmail('');
      setRole('editor');
      void queryClient.invalidateQueries({ queryKey: ['members'] });
    },
  });

  return (
    <form
      className="mt-4 flex flex-wrap items-end gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (email.trim()) add.mutate();
      }}
    >
      <div className="flex flex-1 flex-col gap-1.5" style={{ minWidth: 200 }}>
        <Label htmlFor="add-member-email">Email of an existing account</Label>
        <Input
          id="add-member-email"
          type="email"
          placeholder="teammate@company.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="add-member-role">Role</Label>
        <div className="w-[140px]">
          <RoleSelect
            label="Role for the new member"
            value={role}
            roles={roles}
            onChange={setRole}
          />
        </div>
      </div>
      <Button type="submit" disabled={add.isPending || !email.trim()}>
        Add member
      </Button>
      {add.isError && (
        <p className="w-full text-[12.5px] text-critical-ink">
          {errorMessage(add.error, 'Could not add that member.')}
        </p>
      )}
    </form>
  );
}

function InvitesPanel({ isOwner }: { isOwner: boolean }) {
  const queryClient = useQueryClient();
  const roles = assignableRoles(isOwner);
  const invites = useQuery({ queryKey: ['invites'], queryFn: listInvites });
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<Role>('editor');
  const [created, setCreated] = useState<InviteCreated | null>(null);

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['invites'] });

  const create = useMutation({
    mutationFn: () => createInvite({ email: email.trim(), role }),
    onSuccess: (invite) => {
      setCreated(invite);
      setEmail('');
      setRole('editor');
      invalidate();
    },
  });
  const revoke = useMutation({
    mutationFn: (inviteId: string) => revokeInvite(inviteId),
    onSuccess: invalidate,
  });

  const inviteLink = created
    ? `${window.location.origin}/register?invite=${created.token}`
    : '';

  const pending = (invites.data?.items ?? []).filter(
    (invite) => !invite.accepted_at && !invite.revoked_at,
  );

  const inviteStatus = (invite: Invite): string => {
    if (invite.accepted_at) return 'Accepted';
    if (invite.revoked_at) return 'Revoked';
    if (new Date(invite.expires_at).getTime() < Date.now()) return 'Expired';
    return 'Pending';
  };

  return (
    <Section
      title="Invite links"
      subtitle="Send a one-time link that lets someone create an account and join this workspace."
    >
      <form
        className="mt-4 flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (email.trim()) create.mutate();
        }}
      >
        <div className="flex flex-1 flex-col gap-1.5" style={{ minWidth: 200 }}>
          <Label htmlFor="invite-email">Email</Label>
          <Input
            id="invite-email"
            type="email"
            placeholder="new.teammate@company.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="invite-role">Role</Label>
          <div className="w-[140px]">
            <RoleSelect label="Role for the invite" value={role} roles={roles} onChange={setRole} />
          </div>
        </div>
        <Button type="submit" disabled={create.isPending || !email.trim()}>
          Create invite
        </Button>
        {create.isError && (
          <p className="w-full text-[12.5px] text-critical-ink">
            {errorMessage(create.error, 'Could not create the invite.')}
          </p>
        )}
      </form>

      {created && (
        <SecretReveal
          label={`Invite link for ${created.email}`}
          value={inviteLink}
          hint="Copy it now — this link is shown only once. It expires and can be used a single time."
          onDismiss={() => setCreated(null)}
        />
      )}

      <div className="mt-5">
        <h3 className="text-[13px] font-semibold text-ink-2">Pending invites</h3>
        {invites.isLoading && <p className="mt-2 text-sm text-ink-3">Loading…</p>}
        {!invites.isLoading && pending.length === 0 && (
          <p className="mt-2 text-[13px] text-ink-3">No pending invites.</p>
        )}
        {pending.length > 0 && (
          <ul className="mt-2 divide-y divide-hairline rounded border border-hairline">
            {pending.map((invite) => (
              <li key={invite.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                <div>
                  <span className="text-[13.5px] font-medium text-ink">{invite.email}</span>
                  <span className="ml-2 text-[12.5px] text-ink-3">
                    {ROLE_LABELS[invite.role]} · {inviteStatus(invite)} · expires{' '}
                    {new Date(invite.expires_at).toLocaleDateString()}
                  </span>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={revoke.isPending}
                  onClick={() => revoke.mutate(invite.id)}
                >
                  Revoke
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Section>
  );
}

function MembersTab({ isOwner }: { isOwner: boolean }) {
  const members = useQuery({ queryKey: ['members'], queryFn: listMembers });

  return (
    <div className="space-y-6">
      <Section
        title="Members"
        subtitle="Who can see and change things in this workspace, and what they’re allowed to do."
      >
        {members.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
        {members.isError && (
          <p className="mt-4 text-sm text-critical-ink">Couldn’t load members.</p>
        )}
        {members.data && <MembersList members={members.data.items} isOwner={isOwner} />}
        <div className="mt-6 border-t border-hairline pt-4">
          <h3 className="text-[13px] font-semibold text-ink-2">Add an existing account</h3>
          <p className="mt-0.5 text-[12.5px] text-ink-3">
            Already has a Tamtree account on this instance? Add them straight away. Otherwise, send
            an invite link below.
          </p>
          <AddMemberForm isOwner={isOwner} />
        </div>
      </Section>
      <InvitesPanel isOwner={isOwner} />
    </div>
  );
}

// -- API keys tab -------------------------------------------------------------

function CreateKeyForm({ onCreated }: { onCreated: (key: ApiKeyCreated) => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [scopes, setScopes] = useState<KeyScope[]>(DEFAULT_KEY_SCOPES);

  const create = useMutation({
    mutationFn: () => createKey({ name: name.trim(), scopes }),
    onSuccess: (key) => {
      onCreated(key);
      setName('');
      setScopes(DEFAULT_KEY_SCOPES);
      void queryClient.invalidateQueries({ queryKey: ['api-keys'] });
    },
  });

  const toggleScope = (scope: KeyScope) =>
    setScopes((current) =>
      current.includes(scope) ? current.filter((s) => s !== scope) : [...current, scope],
    );

  return (
    <form
      className="mt-4 space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (name.trim() && scopes.length) create.mutate();
      }}
    >
      <div className="flex max-w-md flex-col gap-1.5">
        <Label htmlFor="key-name">Name</Label>
        <Input
          id="key-name"
          placeholder="Zapier integration"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </div>
      <fieldset>
        <legend className="text-[13px] font-semibold text-ink">What can this key do?</legend>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          {KEY_SCOPES.map((scope) => (
            <label
              key={scope}
              className="flex items-center gap-2.5 rounded border border-hairline px-3 py-2 text-[13px] text-ink"
            >
              <input
                type="checkbox"
                checked={scopes.includes(scope)}
                onChange={() => toggleScope(scope)}
                aria-label={SCOPE_LABELS[scope]}
              />
              <span>
                <span className="font-medium">{SCOPE_LABELS[scope]}</span>{' '}
                <code className="font-mono text-[12px] text-ink-3">{scope}</code>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      {create.isError && (
        <p className="text-[12.5px] text-critical-ink">
          {errorMessage(create.error, 'Could not create the key.')}
        </p>
      )}
      <div className="flex justify-end">
        <Button type="submit" disabled={create.isPending || !name.trim() || !scopes.length}>
          Create key
        </Button>
      </div>
    </form>
  );
}

function KeysTab() {
  const queryClient = useQueryClient();
  const keys = useQuery({ queryKey: ['api-keys'], queryFn: listKeys });
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);

  const revoke = useMutation({
    mutationFn: (keyId: string) => revokeKey(keyId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['api-keys'] }),
  });

  const keyLine = (key: ApiKey) => {
    const scopes = key.scopes.map((s) => SCOPE_LABELS[s as KeyScope] ?? s).join(', ');
    const used = key.last_used_at
      ? `last used ${relativeTime(key.last_used_at)}`
      : 'never used';
    return `${scopes} · ${used}`;
  };

  return (
    <Section
      title="API keys"
      subtitle="Keys authenticate your own apps and scripts against the Tamtree API. Each key is shown once at creation and scoped to exactly what it needs."
    >
      {created && (
        <SecretReveal
          label={`Key “${created.name}” created`}
          value={created.key}
          hint="Copy it now — the full key is shown only once and can’t be retrieved later."
          onDismiss={() => setCreated(null)}
        />
      )}

      {keys.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
      {keys.isError && <p className="mt-4 text-sm text-critical-ink">Couldn’t load keys.</p>}
      {keys.data && keys.data.items.length === 0 && (
        <p className="mt-4 text-[13px] text-ink-3">No API keys yet.</p>
      )}
      {keys.data && keys.data.items.length > 0 && (
        <ul className="mt-4 divide-y divide-hairline rounded border border-hairline">
          {keys.data.items.map((key) => {
            const revoked = key.revoked_at !== null;
            return (
              <li key={key.id} className="flex items-center justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-[13.5px] font-medium text-ink">{key.name}</span>
                    <code className="font-mono text-[12.5px] text-ink-3">{key.prefix}…</code>
                    {revoked ? (
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                        Revoked
                      </span>
                    ) : (
                      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                        Active
                      </span>
                    )}
                  </div>
                  <div className="mt-0.5 text-[12.5px] text-ink-3">{keyLine(key)}</div>
                </div>
                {!revoked && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={revoke.isPending}
                    onClick={() => revoke.mutate(key.id)}
                  >
                    Revoke
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}

      <div className="mt-6 border-t border-hairline pt-4">
        <h3 className="text-[13px] font-semibold text-ink-2">Create a key</h3>
        <CreateKeyForm onCreated={setCreated} />
      </div>
    </Section>
  );
}

// -- Code security tab (D-CN8 egress policy) ----------------------------------

/**
 * The workspace bound on Code-node internet access. Admin-only, and framed as a
 * tightening: the default is "no restriction", and turning the bound on is what
 * closes the accepted risk at `network: full`. A node still picks its own level;
 * this caps what that choice is allowed to be.
 */
function CodeSecurityTab() {
  const queryClient = useQueryClient();
  const policy = useQuery({ queryKey: ['code-egress-policy'], queryFn: getCodeEgressPolicy });

  // Local edit state, seeded from the server and only while the user hasn't
  // started editing — the same dirty-guard the Workspace tab uses.
  const [allowFull, setAllowFull] = useState(true);
  const [hosts, setHosts] = useState('');
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (policy.data && !dirty) {
      setAllowFull(policy.data.allow_full);
      setHosts(policy.data.allowed_hosts.join('\n'));
    }
  }, [policy.data, dirty]);

  const parsedHosts = () =>
    hosts
      .split(/[\n,]/)
      .map((h) => h.trim())
      .filter(Boolean);

  const save = useMutation({
    mutationFn: () => setCodeEgressPolicy({ allowed_hosts: parsedHosts(), allow_full: allowFull }),
    onSuccess: (updated) => {
      setDirty(false);
      queryClient.setQueryData(['code-egress-policy'], updated);
    },
  });

  const clear = useMutation({
    mutationFn: clearCodeEgressPolicy,
    onSuccess: () => {
      setDirty(false);
      void queryClient.invalidateQueries({ queryKey: ['code-egress-policy'] });
    },
  });

  if (policy.isLoading) return <p className="text-sm text-ink-3">Loading…</p>;
  if (policy.isError || !policy.data)
    return <p className="text-sm text-critical-ink">Couldn’t load the policy.</p>;

  const restricted = policy.data.restricted;

  return (
    <Section
      title="Code internet access"
      subtitle="Limit what the internet a Code step can reach across this workspace. A step still chooses its own level — this caps what it’s allowed to pick."
    >
      <div className="mt-4 max-w-xl space-y-5">
        <div
          className={`rounded border px-3 py-2 text-[13px] ${
            restricted
              ? 'border-hairline bg-surface-2 text-ink-2'
              : 'border-warning bg-warning-soft text-ink-2'
          }`}
        >
          {restricted
            ? 'A bound is set. New or edited steps must stay within it.'
            : 'No bound is set yet — steps may request full internet access. Set one below to restrict them.'}
        </div>

        <label className="flex items-start gap-2.5">
          <input
            type="checkbox"
            className="mt-0.5 accent-brand"
            checked={allowFull}
            onChange={(event) => {
              setAllowFull(event.target.checked);
              setDirty(true);
            }}
          />
          <span>
            <span className="text-[13.5px] font-medium text-ink">Allow full internet access</span>
            <span className="mt-0.5 block text-[12px] text-ink-3">
              When off, a step can only reach the websites you list below — the “Full access”
              option is refused when a flow is saved or run.
            </span>
          </span>
        </label>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="egress-hosts">Allowed websites</Label>
          <textarea
            id="egress-hosts"
            rows={4}
            value={hosts}
            onChange={(event) => {
              setHosts(event.target.value);
              setDirty(true);
            }}
            placeholder={'api.example.com\nhooks.slack.com'}
            className={`${fieldClass} font-mono text-[13px]`}
          />
          <p className="text-[12px] text-ink-3">
            One host per line. A step’s allow-list may only use these (a subdomain of a listed
            domain counts). Leave empty to allow any host a step lists.
          </p>
        </div>

        {save.isError && (
          <p className="text-sm text-critical-ink">
            {errorMessage(save.error, 'Could not save the policy.')}
          </p>
        )}
        {save.isSuccess && !dirty && <p className="text-sm text-good-ink">Saved.</p>}

        <div className="flex items-center justify-between">
          {restricted ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => clear.mutate()}
              disabled={clear.isPending}
            >
              {clear.isPending ? 'Removing…' : 'Remove restriction'}
            </Button>
          ) : (
            <span />
          )}
          <Button type="button" onClick={() => save.mutate()} disabled={!dirty || save.isPending}>
            {save.isPending ? 'Saving…' : 'Save policy'}
          </Button>
        </div>
      </div>
    </Section>
  );
}

// -- Audit tab ----------------------------------------------------------------

function AuditTab() {
  const first = useQuery({ queryKey: ['audit'], queryFn: () => listAudit() });
  const [extra, setExtra] = useState<AuditEntry[]>([]);
  const [before, setBefore] = useState<string | null | undefined>(undefined);
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreError, setMoreError] = useState(false);

  useEffect(() => {
    if (first.data) setBefore(first.data.next_before);
  }, [first.data]);

  const entries = [...(first.data?.items ?? []), ...extra];

  const loadMore = async () => {
    if (!before) return;
    setLoadingMore(true);
    setMoreError(false);
    try {
      const page = await listAudit({ before });
      setExtra((current) => [...current, ...page.items]);
      setBefore(page.next_before);
    } catch {
      setMoreError(true);
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <Section
      title="Audit log"
      subtitle="Every configuration change and approval in this workspace, newest first."
    >
      {first.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
      {first.isError && <p className="mt-4 text-sm text-critical-ink">Couldn’t load the audit log.</p>}
      {first.data && entries.length === 0 && (
        <p className="mt-4 text-[13px] text-ink-3">Nothing recorded yet.</p>
      )}
      {entries.length > 0 && (
        <div className="mt-4 overflow-x-auto rounded border border-hairline">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4 py-2.5 font-semibold">Action</th>
                <th className="px-4 py-2.5 font-semibold">Who</th>
                <th className="px-4 py-2.5 font-semibold">Target</th>
                <th className="px-4 py-2.5 font-semibold">Outcome</th>
                <th className="px-4 py-2.5 font-semibold">When</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id} className="border-b border-hairline last:border-b-0">
                  <td className="px-4 py-2.5 font-mono text-[12.5px] text-ink">{entry.action}</td>
                  <td className="px-4 py-2.5 text-ink-2">
                    {entry.actor_name || entry.actor_user_id || 'System'}
                    {entry.actor_role && (
                      <span className="ml-1 text-[12px] text-ink-3">({entry.actor_role})</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-ink-3">
                    {entry.target_type}
                    {entry.target_id ? ` · ${entry.target_id.slice(0, 8)}` : ''}
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={
                        entry.outcome === 'denied' || entry.outcome === 'error'
                          ? 'text-critical-ink'
                          : 'text-ink-2'
                      }
                    >
                      {entry.outcome}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-ink-3">{formatTimestamp(entry.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {moreError && (
        <p className="mt-3 text-[12.5px] text-critical-ink">Couldn’t load more — try again.</p>
      )}
      {before && (
        <div className="mt-4">
          <Button variant="ghost" size="sm" disabled={loadingMore} onClick={() => void loadMore()}>
            {loadingMore ? 'Loading…' : 'Load more'}
          </Button>
        </div>
      )}
    </Section>
  );
}

// -- Page ---------------------------------------------------------------------

function AdminOnly() {
  return (
    <div className="p-8">
      <h1 className="font-display text-xl font-semibold text-ink">Settings</h1>
      <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
        <p className="text-sm text-ink-2">Workspace settings are admin-only.</p>
        <p className="mt-1 max-w-md text-[13px] text-ink-3">
          Ask a workspace admin or owner to change members, API keys, or workspace details for you.
        </p>
      </div>
    </div>
  );
}

export function SettingsPage() {
  const { data: user, isLoading } = useSession();
  const [tab, setTab] = useState<TabId>('workspace');

  if (isLoading) return <p className="p-8 text-sm text-ink-3">Loading…</p>;

  const role = user?.role;
  const isAdmin = role === 'admin' || role === 'owner';
  const isOwner = role === 'owner';

  if (!isAdmin) return <AdminOnly />;

  return (
    <div className="p-8">
      <div>
        <h1 className="font-display text-xl font-semibold text-ink">Settings</h1>
        <p className="mt-1 text-sm text-ink-3">
          Workspace, people and keys — the controls that keep everything safe and affordable.
        </p>
      </div>

      <div className="mt-5 flex gap-1 border-b border-hairline" role="tablist">
        {TABS.map((entry) => (
          <button
            key={entry.id}
            type="button"
            role="tab"
            aria-selected={tab === entry.id}
            className={`-mb-px border-b-2 px-3.5 py-2 text-[13.5px] font-semibold ${
              tab === entry.id
                ? 'border-brand text-brand-ink'
                : 'border-transparent text-ink-3 hover:text-ink'
            }`}
            onClick={() => setTab(entry.id)}
          >
            {entry.label}
          </button>
        ))}
      </div>

      <div className="mt-6 max-w-4xl">
        {tab === 'workspace' && <WorkspaceTab />}
        {tab === 'members' && <MembersTab isOwner={isOwner} />}
        {tab === 'keys' && <KeysTab />}
        {tab === 'code' && <CodeSecurityTab />}
        {tab === 'audit' && <AuditTab />}
      </div>
    </div>
  );
}
