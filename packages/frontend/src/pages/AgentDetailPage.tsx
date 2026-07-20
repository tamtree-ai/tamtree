/**
 * /agents/:id — configure a reusable agent (P-AGENTS): instructions, model,
 * persona, policies, and skill/tool/knowledge attachments. Every save publishes
 * a new agent version; crews referencing this agent pick up the change.
 *
 * Since Task 3.1 this page is a header over the shared `AgentConfigSections` +
 * `useAgentEditor`; the canvas config drawer renders the same pair, so the two
 * surfaces cannot drift.
 */

import { Link, useParams } from 'react-router';

import { Button } from '../components/ui/button';
import { AgentConfigSections } from '../components/attachments/AgentConfigSections';
import { useAgentEditor } from '../components/attachments/useAgentEditor';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';

export function AgentDetailPage() {
  const { id = '' } = useParams<{ id: string }>();
  const { form, set, toggle, save, agentQuery } = useAgentEditor(id);
  const catalogs = useAttachmentCatalogs();

  if (agentQuery.isLoading || !form || !agentQuery.data) {
    return <p className="p-8 text-sm text-ink-3">Loading…</p>;
  }
  const agent = agentQuery.data;
  if (agentQuery.isError) {
    return (
      <div className="p-8">
        <Link to="/agents" className="text-sm text-brand hover:underline">
          ← Agents
        </Link>
        <p className="mt-4 text-sm text-critical-ink">Couldn’t load this agent.</p>
      </div>
    );
  }

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/agents" className="text-sm text-brand hover:underline">
            ← Agents
          </Link>
          <h1 className="mt-1 text-xl font-semibold text-ink">{agent.name}</h1>
          <p className="mt-1 text-sm text-ink-3">
            Version {agent.version} · edits apply to every crew that references this agent.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {save.isError && (
            <span className="text-sm text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Save failed.'}
            </span>
          )}
          {save.isSuccess && !save.isPending && (
            <span className="text-sm text-good-ink">Saved</span>
          )}
          <Button disabled={save.isPending || form.name.trim() === ''} onClick={() => save.mutate()}>
            Save changes
          </Button>
        </div>
      </div>

      <div className="mt-6">
        <AgentConfigSections
          form={form}
          set={set}
          toggle={toggle}
          catalogs={catalogs}
          variant="page"
        />
      </div>
    </div>
  );
}
