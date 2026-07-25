/**
 * /agents/:id — configure a reusable agent (P-AGENTS): instructions, model,
 * persona, policies, and skill/tool/knowledge attachments. Every save publishes
 * a new agent version; crews referencing this agent pick up the change.
 *
 * The page is a header and a save bar over the shared `AgentConfigSections` +
 * `useAgentEditor`; the canvas config drawer renders the same pair, so the two
 * surfaces cannot drift.
 *
 * Task 1.5 replaced the lone header Save with a sticky bar that only appears
 * when something has changed, and names what saving does — "Save & publish v8",
 * because a save here is an immutable version bump, not a quiet write (IA3/AD5).
 *
 * Unsaved-work guard: `beforeunload` covers reload and tab close, and the page's
 * own back link confirms first. In-app navigation *elsewhere* (the sidebar) is
 * not blocked: `useBlocker` needs a data router and this app mounts a
 * declarative `<BrowserRouter>` (main.tsx), so a real router blocker means
 * migrating the whole app to `createBrowserRouter` — an owner's call, recorded
 * as the one open deviation from D-AI6.
 */

import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';

import { Button } from '../components/ui/button';
import { AgentConfigSections } from '../components/attachments/AgentConfigSections';
import { useAgentEditor } from '../components/attachments/useAgentEditor';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';

export function AgentDetailPage() {
  const { id = '' } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { form, set, toggle, attach, picked, discard, save, agentQuery, dirty } =
    useAgentEditor(id);
  const catalogs = useAttachmentCatalogs();
  // Cleared as soon as the form changes again, so a stale "Saved" never sits
  // next to fresh edits.
  const [justSaved, setJustSaved] = useState(false);

  useEffect(() => {
    if (!dirty) return;
    setJustSaved(false);
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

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
  if (agentQuery.isLoading || !form || !agentQuery.data) {
    return <p className="p-8 text-sm text-ink-3">Loading…</p>;
  }
  const agent = agentQuery.data;

  const leave = () => {
    if (dirty && !window.confirm('Discard unsaved changes?')) return;
    void navigate('/agents');
  };

  return (
    <div className="p-8 pb-24">
      <div className="flex items-start justify-between gap-6">
        <div className="min-w-0">
          <button type="button" onClick={leave} className="text-sm text-brand hover:underline">
            ← Agents
          </button>
          <div className="mt-1 flex items-center gap-2">
            <span aria-hidden className="text-[18px]">
              ✦
            </span>
            <h1 className="truncate text-xl font-semibold text-ink">{agent.name}</h1>
            <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
              v{agent.version}
            </span>
          </div>
          <p className="mt-1 text-sm text-ink-3">
            Edits apply to every crew that uses this agent.
          </p>
        </div>
        {justSaved && !dirty && (
          <span className="shrink-0 text-sm text-good-ink">Saved as v{agent.version}</span>
        )}
      </div>

      <div className="mt-6">
        <AgentConfigSections
          form={form}
          set={set}
          toggle={toggle}
          attach={attach}
          picked={picked}
          agent={agent}
          catalogs={catalogs}
          variant="page"
        />
      </div>

      {dirty && (
        <div
          role="region"
          aria-label="Unsaved changes"
          className="fixed inset-x-0 bottom-0 z-40 border-t border-hairline bg-surface/95 px-8 py-4 shadow-card-lg backdrop-blur-[6px]"
        >
          <div className="flex items-center justify-between gap-4">
            <div className="min-w-0 text-[13px] text-ink-2">
              {save.isError ? (
                <span className="text-critical-ink">
                  {save.error instanceof Error ? save.error.message : 'Save failed.'}
                </span>
              ) : (
                <span>You have unsaved changes.</span>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <Button variant="ghost" onClick={discard} disabled={save.isPending}>
                Discard
              </Button>
              <Button
                disabled={save.isPending || form.name.trim() === ''}
                onClick={() =>
                  save.mutate(undefined, {
                    onSuccess: () => setJustSaved(true),
                  })
                }
              >
                {save.isPending ? 'Saving…' : `Save & publish v${agent.version + 1}`}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
