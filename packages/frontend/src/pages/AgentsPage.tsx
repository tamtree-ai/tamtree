/**
 * /agents — WS3/WS9 reusable agents (P-AGENTS). Each agent is a job description
 * (instructions), a model, and the tools/knowledge/skills it may use; build one
 * once and reference it from any crew. This page lists them and creates new
 * ones; full configuration (attachments) happens on the detail page.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { type Agent, createAgent, deleteAgent, listAgents } from '../lib/agents';
import { formatTimestamp } from '../lib/format';
import { cn } from '../lib/utils';

const EMPTY_FORM = { name: '', instructions: '' };

export function AgentsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['agents'] });

  const create = useMutation({
    mutationFn: () =>
      createAgent({
        name: form.name.trim(),
        instructions: form.instructions.trim() || undefined,
      }),
    onSuccess: (agent: Agent) => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
      navigate(`/agents/${agent.id}`); // land on the detail page to configure it
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteAgent(id),
    onSuccess: invalidate,
  });

  const canSave = form.name.trim() !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Agents</h1>
          <p className="mt-1 text-sm text-ink-3">
            Your reusable AI teammates — a job description, a model, and the tools and knowledge
            each may use. Build one once and reference it from any crew.
          </p>
        </div>
        <Button onClick={() => setAdding((open) => !open)}>
          {adding ? 'Cancel' : 'New agent'}
        </Button>
      </div>

      {adding && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="agent-name">Name</Label>
              <Input
                id="agent-name"
                placeholder="e.g. Support Lead"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="agent-instructions">What should this agent do?</Label>
              <textarea
                id="agent-instructions"
                rows={5}
                placeholder="Write it like you'd brief a new teammate…"
                value={form.instructions}
                onChange={(event) => setForm({ ...form, instructions: event.target.value })}
                className={cn(
                  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
              />
            </div>
          </div>
          {create.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || create.isPending}>
              Create agent
            </Button>
          </div>
        </form>
      )}

      {agents.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {agents.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your agents — refresh to try again.
        </p>
      )}

      {agents.data && agents.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No agents yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Create an agent, then reference it from a crew’s lead.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAdding(true)}>
            Create your first agent
          </Button>
        </div>
      )}

      {agents.data && agents.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Model</th>
                <th className="px-4.5 py-2.5 font-semibold">Version</th>
                <th className="px-4.5 py-2.5 font-semibold">Updated</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {agents.data.items.map((agent: Agent) => (
                <tr
                  key={agent.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => navigate(`/agents/${agent.id}`)}
                >
                  <td className="px-4.5 py-3 font-medium text-ink">{agent.name}</td>
                  <td className="px-4.5 py-3 text-ink-2">
                    {agent.model_profile_name ?? 'Workspace default'}
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">v{agent.version}</td>
                  <td className="px-4.5 py-3 text-ink-2">{formatTimestamp(agent.updated_at)}</td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={remove.isPending}
                      onClick={(event) => {
                        event.stopPropagation();
                        remove.mutate(agent.id);
                      }}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
