/**
 * AgentConfigDrawer — configure the crew's lead agent without leaving the
 * workflow (Task 3.2, DoD-3). A read-through tile used to be a one-way door: it
 * navigated to `/agents/{id}`, dropping the canvas, the selection, and the crew
 * chat. Now it takes over the editor's third-column panel cell, scrolled to
 * the tile's section, with the full `AgentConfigSections` form and an "Open
 * full editor" escape hatch (IM4) for anyone who wants the page anyway.
 *
 * issues-manual #4: this used to render as a `SlidePanel` — a fixed,
 * whole-screen overlay — which covered the crew's test-chat panel rather than
 * coexisting with it the way the ordinary node inspector does. `ParamPanel`
 * and the chat/composer panels already share the third column via a CSS
 * `hidden` swap (`EditorSidePanel`, `FlowCanvas.tsx`); this now takes the same
 * cell the same way instead of a modal overlay above everything.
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

import { X } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Link } from 'react-router';

import { AgentConfigSections } from '../components/attachments/AgentConfigSections';
import { revealAgentAnchor, type AgentFacet } from '../components/attachments/agent-anchors';
import { scrollWithin } from './inspector-focus';
import { useAgentEditor } from '../components/attachments/useAgentEditor';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { Button } from '../components/ui';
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
    // `model` and `memory` sit inside the Advanced-settings disclosure, so the
    // anchor must be revealed (its ancestor `<details>` opened) before it can
    // be scrolled to.
    const target = revealAgentAnchor(body.current, anchor);
    // Scroll the panel's own container, never `scrollIntoView`. That default
    // is `inline: 'nearest'`, which walks *every* scrollable ancestor — and
    // the editor grid above is `overflow-hidden`, so the moment this panel
    // overflowed by a pixel the reveal dragged the whole editor sideways and
    // took the left column off-screen with it. Setting `scrollTop` on the
    // container reaches exactly one element, the one that owns the scrollbar.
    if (target) scrollWithin(body.current, target);
  }, [anchor, form]);

  const agent = agentQuery.data;
  const close = guardedClose(dirty && !save.isPending, onClose);

  return (
    /* `min-w-0` alongside `min-h-0`: a grid item defaults to `min-width:auto`
       and so refuses to shrink under its content — the non-shrinking "Save
       changes" footer sets a ~150px min-content width, which is what let this
       drawer overflow its track and slide the whole editor sideways. The track
       is sized correctly now (`RIGHT_DOCK_TRACK`); this is the belt to that
       braces, so no future track width can blow the panel out again. */
    <div className="grid h-full min-h-0 min-w-0 grid-rows-[auto_minmax(0,1fr)_auto] border-l border-line bg-surface">
      <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 className="truncate text-lg font-semibold text-ink">{agent?.name ?? 'Agent'}</h2>
          {agent && (
            <p className="mt-1 text-sm text-ink-3">
              Version {agent.version} · saving changes it in every draft that uses it; published workflows pick it up when they're next published ·{' '}
              <Link to={`/agents/${agentId}`} className="text-brand hover:underline">
                Open full editor
              </Link>
            </p>
          )}
        </div>
        {/* No other close route in this variant: there is no overlay to click
            through and Escape is not bound here, so the ✕ is the one guarded
            path back to whatever the cell showed before. */}
        <button
          type="button"
          aria-label="Close"
          className="-mr-1 shrink-0 rounded-full p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
          onClick={close}
        >
          <X className="h-4 w-4" aria-hidden />
        </button>
      </div>
      <div ref={body} className="min-h-0 overflow-y-auto px-4 py-4">
        {agentQuery.isError ? (
          <p className="text-sm text-danger-ink">Couldn’t load this agent.</p>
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
      <div className="flex items-center justify-end gap-3 border-t border-line px-4 py-3">
        {save.isError && (
          <span className="mr-auto text-sm text-danger-ink">
            {save.error instanceof Error ? save.error.message : 'Save failed.'}
          </span>
        )}
        {save.isSuccess && !save.isPending && !dirty && (
          <span className="mr-auto text-sm text-good-ink">Saved</span>
        )}
        <Button
          disabled={save.isPending || !form || form.name.trim() === ''}
          onClick={() => save.mutate()}
        >
          {save.isPending ? 'Saving…' : 'Save changes'}
        </Button>
      </div>
    </div>
  );
}
