/**
 * Task 3.3 — the header's Duplicate button and Delete (overflow menu).
 *
 * Duplicate is client-side only (no server endpoint): `createAgent` with the
 * current *form* values (not the loaded agent — an unsaved edit duplicates
 * as edited, matching "duplicate what you see"), named "Copy of {name}",
 * retrying with " 2", " 3" … on a 409 name collision.
 *
 * Delete reuses the existing `DELETE /api/agents/{id}` — the only new
 * behaviour is the usage-aware confirm: zero usage is a plain confirm,
 * non-zero requires typing the agent's name (task 3.2's usage endpoint,
 * fetched fresh when the dialog opens rather than trusted from whenever the
 * header subtitle last loaded).
 */

import { useMutation, useQuery } from '@tanstack/react-query';
import { Copy, MoreHorizontal, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router';

import { formToCreate, type AgentFormState } from '../components/attachments/agent-form';
import { Button, ConfirmDialog, Menu, MenuContent, MenuItem, MenuTrigger, Tooltip, useToast } from '../components/ui';
import { ApiError } from '../lib/api';
import { createAgent, deleteAgent, getAgentUsage } from '../lib/agents';

const MAX_DUPLICATE_ATTEMPTS = 20;

export interface AgentHeaderActionsProps {
  agentId: string;
  form: AgentFormState;
}

export function AgentHeaderActions({ agentId, form }: AgentHeaderActionsProps) {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [deleting, setDeleting] = useState(false);

  const duplicate = useMutation({
    mutationFn: async () => {
      const baseName = form.name.trim();
      let name = `Copy of ${baseName}`;
      for (let attempt = 1; attempt <= MAX_DUPLICATE_ATTEMPTS; attempt++) {
        try {
          return await createAgent(formToCreate(form, name));
        } catch (error) {
          const collision = error instanceof ApiError && error.status === 409;
          if (!collision || attempt === MAX_DUPLICATE_ATTEMPTS) throw error;
          name = `Copy of ${baseName} ${attempt + 1}`;
        }
      }
      // Unreachable — the loop always returns or throws — but keeps the
      // mutationFn's return type `Agent`, not `Agent | undefined`.
      throw new Error('Could not find an available name.');
    },
    onSuccess: (created) => {
      toast(`Duplicated as “${created.name}”.`, 'success');
      void navigate(`/agents/${created.id}`);
    },
    onError: () => toast('Could not duplicate this agent.', 'error'),
  });

  const usageQuery = useQuery({
    queryKey: ['agent', agentId, 'usage'],
    queryFn: () => getAgentUsage(agentId),
    enabled: deleting,
  });
  /* Any workflow that references this agent — a crew whose lead or member is
     based on it, or a pipeline with an Agent step (`_AGENT_ID_REFS` is node-type
     agnostic), so the copy says "workflow". */
  const usedByFlows = usageQuery.data?.items ?? [];

  const del = useMutation({
    mutationFn: () => deleteAgent(agentId),
    onSuccess: () => {
      setDeleting(false);
      toast('Agent deleted.', 'success');
      void navigate('/agents');
    },
    onError: () => toast('Could not delete this agent.', 'error'),
  });

  return (
    <>
      <Button
        variant="ghost"
        onClick={() => duplicate.mutate()}
        disabled={duplicate.isPending}
        icon={<Copy className="h-4 w-4" aria-hidden />}
      >
        {duplicate.isPending ? 'Duplicating…' : 'Duplicate'}
      </Button>
      <Menu>
        <Tooltip content={`More actions for ${form.name || 'this agent'}`}>
          <MenuTrigger asChild>
            <button
              type="button"
              aria-label={`More actions for ${form.name || 'this agent'}`}
              className="rounded-btn bg-surface p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
            >
              <MoreHorizontal size={15} aria-hidden />
            </button>
          </MenuTrigger>
        </Tooltip>
        <MenuContent align="end">
          <MenuItem danger icon={<Trash2 className="h-4 w-4" aria-hidden />} onSelect={() => setDeleting(true)}>
            Delete
          </MenuItem>
        </MenuContent>
      </Menu>

      <ConfirmDialog
        isOpen={deleting}
        onClose={() => setDeleting(false)}
        onConfirm={() => del.mutate()}
        title="Delete this agent?"
        description={
          usedByFlows.length > 0
            ? `This agent is used by ${usedByFlows.length} workflow${
                usedByFlows.length === 1 ? '' : 's'
              } — those workflows will fail to resolve it.`
            : 'This can’t be undone.'
        }
        confirmLabel="Delete"
        danger
        // Disabled while usage is still loading, not just while deleting —
        // confirming before we know whether this needs a typed name would
        // let a used agent slip through the simple-confirm path on a slow
        // connection.
        isConfirming={del.isPending || usageQuery.isLoading}
        error={del.isError ? 'Could not delete this agent. Try again.' : null}
        requireTypedConfirmation={usedByFlows.length > 0 ? form.name.trim() : undefined}
      >
        {usedByFlows.length > 0 && (
          <ul className="list-disc pl-5 text-sm text-ink-2">
            {usedByFlows.map((flow) => (
              <li key={flow.flow_id}>{flow.name}</li>
            ))}
          </ul>
        )}
      </ConfirmDialog>
    </>
  );
}
