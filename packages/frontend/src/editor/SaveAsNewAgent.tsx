/**
 * LA5 Save as new agent: the action in the agent card's state line ("N follow
 * <agent> · M overridden · **Save as new agent**").
 *
 * It turns this crew's changes to an agent into an agent of its own
 * (`POST /api/agents/{base}/derive`, which applies them by the harness's
 * rules), then hands the new agent's id to `onSaved`, which points the lead or
 * member at it and drops its overrides in one undo step. The new agent keeps
 * no link to its base, and the toast says so.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button, Input, Popover, PopoverContent, PopoverTrigger, useToast } from '../components/ui';
import { deriveAgent } from '../lib/agents';
import { ApiError } from '../lib/api';
import type { MemberRecord } from './members-projection';

export interface SaveAsNewAgentProps {
  baseId: string;
  baseLabel: string;
  /** The crew's name, for the default "<agent> (<crew>)". */
  crewName?: string;
  record: MemberRecord;
  onSaved: (agentId: string) => void;
}

export function defaultSavedAgentName(baseLabel: string, crewName?: string): string {
  const crew = crewName?.trim();
  return crew ? `${baseLabel} (${crew})` : `${baseLabel} (copy)`;
}

export function SaveAsNewAgent(props: SaveAsNewAgentProps) {
  const [open, setOpen] = useState(false);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger className="font-semibold text-brand hover:underline">
        Save as new agent
      </PopoverTrigger>
      <PopoverContent className="w-[320px] p-3">
        {/* Mounted only while open, so the toast and query hooks it needs are
            only asked for when someone uses it. */}
        <SaveAsNewAgentForm {...props} onClose={() => setOpen(false)} />
      </PopoverContent>
    </Popover>
  );
}

function SaveAsNewAgentForm({
  baseId,
  baseLabel,
  crewName,
  record,
  onSaved,
  onClose,
}: SaveAsNewAgentProps & { onClose: () => void }) {
  const [name, setName] = useState(() => defaultSavedAgentName(baseLabel, crewName));
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const save = useMutation({
    mutationFn: () => deriveAgent(baseId, { name: name.trim(), overrides: record }),
    onSuccess: (agent) => {
      void queryClient.invalidateQueries({ queryKey: ['agents'] });
      onSaved(agent.id);
      toast(`Saved as ${agent.name}. Changes to ${baseLabel} no longer reach this crew.`, 'success', {
        action: {
          label: `Open ${agent.name}`,
          onClick: () => window.open(`/agents/${agent.id}`, '_blank', 'noopener'),
        },
      });
      onClose();
    },
  });

  const error =
    save.error instanceof ApiError
      ? save.error.status === 409
        ? 'An agent with this name already exists.'
        : save.error.message
      : save.error
        ? 'Could not save the agent. Try again.'
        : null;

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (name.trim()) save.mutate();
      }}
    >
      <label className="flex flex-col gap-1 text-sm font-medium text-ink-2">
        Name
        <Input
          autoFocus
          value={name}
          onChange={(event) => setName(event.target.value)}
          aria-invalid={error ? true : undefined}
        />
      </label>
      <p className="text-xs text-ink-3">
        A new agent with this crew's changes. It won't follow later changes to {baseLabel}.
      </p>
      {error && (
        <p role="alert" className="text-xs text-danger-ink">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={!name.trim() || save.isPending}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
      </div>
    </form>
  );
}
