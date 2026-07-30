/**
 * AgentConfigDrawer — configure the crew's lead agent without leaving the
 * workflow (Task 3.2, DoD-3). A read-through tile used to be a one-way door: it
 * navigated to `/agents/{id}`, dropping the canvas, the selection, and the crew
 * chat. Now it opens this drawer over the editor, scrolled to the tile's
 * section, with the full `AgentConfigSections` form and an "Open full editor"
 * escape hatch (IM4) for anyone who wants the page anyway.
 *
 * Saving goes through the shared `useAgentEditor`, so the drawer and the page
 * PATCH identically — including the fact that an agent PATCH activates
 * immediately, with no draft/publish gate (CW9's pre-existing server behavior,
 * out of scope here). If CW9 lands, both surfaces inherit the gated flow from
 * that one hook.
 *
 * The strip refreshing after a save is not wired here: the save invalidates
 * `['agent', id]`, which is the key `AgentReadthrough` fetches on (IM4).
 */

import { useEffect, useRef } from 'react';
import { Link } from 'react-router';

import { AgentConfigSections } from '../components/attachments/AgentConfigSections';
import { revealAgentAnchor, type AgentFacet } from '../components/attachments/agent-anchors';
import { useAgentEditor } from '../components/attachments/useAgentEditor';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { SlidePanel } from '../components/ui/slide-panel';
import { Button } from '../components/ui/button';
import { guardedClose } from '../lib/guarded-close';
import { facetAnchorId } from './agent-config-drawer';

export interface AgentConfigDrawerProps {
  agentId: string;
  /** The section to open at — the tile that was clicked. */
  facet?: AgentFacet | null;
  onClose: () => void;
}

export function AgentConfigDrawer({ agentId, facet, onClose }: AgentConfigDrawerProps) {
  const { form, set, toggle, attach, picked, save, agentQuery, dirty } = useAgentEditor(agentId);
  const catalogs = useAttachmentCatalogs();
  const body = useRef<HTMLDivElement | null>(null);

  /* Scroll to the clicked tile's section once the form has rendered it. Runs on
     `facet` too: clicking another tile while the drawer is open re-scrolls
     rather than reopening. */
  const anchor = facetAnchorId(facet);
  useEffect(() => {
    if (!anchor || !form || !body.current) return;
    // The section lives inside the panel's own scroll container, so scrolling
    // it into view moves the drawer, not the page behind it. `model` and
    // `memory` now sit inside the Advanced-settings disclosure, so the anchor
    // must be revealed (its ancestor `<details>` opened) before it can scroll.
    revealAgentAnchor(body.current, anchor)?.scrollIntoView({ block: 'start' });
  }, [anchor, form]);

  const agent = agentQuery.data;
  const close = guardedClose(dirty && !save.isPending, onClose);

  return (
    <SlidePanel
      isOpen
      onClose={close}
      title={agent?.name ?? 'Agent'}
      subtitle={
        agent ? (
          <span>
            Version {agent.version} · changes apply to every crew using this agent ·{' '}
            <Link to={`/agents/${agentId}`} className="text-brand hover:underline">
              Open full editor
            </Link>
          </span>
        ) : undefined
      }
      footer={
        <div className="flex w-full items-center justify-end gap-3">
          {save.isError && (
            <span className="mr-auto text-sm text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Save failed.'}
            </span>
          )}
          {save.isSuccess && !save.isPending && !dirty && (
            <span className="mr-auto text-sm text-good-ink">Saved</span>
          )}
          {/* No footer "Close": the panel's own ✕, Escape and overlay click all
              route through the same guarded `close`, and a second control with
              the same name would only make the dirty prompt harder to reason
              about. */}
          <Button
            disabled={save.isPending || !form || form.name.trim() === ''}
            onClick={() => save.mutate()}
          >
            {save.isPending ? 'Saving…' : 'Save changes'}
          </Button>
        </div>
      }
    >
      <div ref={body}>
        {agentQuery.isError ? (
          <p className="text-sm text-critical-ink">Couldn’t load this agent.</p>
        ) : !form ? (
          <p className="text-sm text-ink-3">Loading…</p>
        ) : (
          <AgentConfigSections
            form={form}
            set={set}
            toggle={toggle}
            attach={attach}
            picked={picked}
            agent={agent}
            catalogs={catalogs}
            variant="drawer"
          />
        )}
      </div>
    </SlidePanel>
  );
}
