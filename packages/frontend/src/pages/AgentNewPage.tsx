/**
 * /agents/new — the agent form, before the agent exists.
 *
 * The listing's primary used to toggle a two-field box under the header (name
 * and instructions) which created the record and bounced you to
 * `/agents/:id` to do the actual configuring. That is two forms for one job:
 * the fields you were given were never the fields you needed, and the ones you
 * needed only appeared after a record had already been written. This page is
 * the same form the detail page renders — `AgentConfigSections` — with nothing
 * saved yet.
 *
 * **It shares that component rather than resembling it.** `AgentConfigSections`
 * already takes `agent` optionally: the prop only supplies the D-AI4 summaries
 * that *name* attached rows, and a record with no attachments has none to name.
 * So the create page passes no `agent` and every section — tools, skills,
 * knowledge, voice and rules — works unchanged. A second "create" form would
 * have started identical and drifted by the first field either side added.
 *
 * **No rail, so no `DETAIL_GRID`.** Insights, usage and version history are all
 * measurements of runs that have not happened. Per the detail-page skill's zone
 * 4, a page with no measurable rail content is a single `max-w-[760px]` column
 * inside `DETAIL_PAGE_WRAPPER` — the same width the grid's editor track gets —
 * rather than a two-column grid with a column of em dashes in it. That is
 * conformance, not an exception.
 *
 * There is no `StickyActionBar` either: the bar's job is to notice unsaved
 * changes against a saved record, and nothing here has been saved. The primary
 * lives in the sticky hero, where it is on screen before you have typed
 * anything, exactly as on the detail page.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Bot } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';

import { AgentConfigSections } from '../components/attachments/AgentConfigSections';
import { emptyAgentForm, formToCreate } from '../components/attachments/agent-form';
import { useAgentFormState } from '../components/attachments/useAgentEditor';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { Button, DETAIL_PAGE_FRAME, DETAIL_PAGE_WRAPPER, PageHeader, useToast } from '../components/ui';
import { useLeaveGuard, usePageHeader } from '../layouts/AppShell';
import { type Agent, createAgent } from '../lib/agents';

export function AgentNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [initialForm] = useState(emptyAgentForm);
  const { form, picked, set, toggle, attach } = useAgentFormState(initialForm);
  const catalogs = useAttachmentCatalogs();
  // `useAgentFormState` types `form` nullable for the detail page, which has no
  // form until its agent loads. Seeded from `emptyAgentForm`, this one never is.
  const draft = form ?? initialForm;
  const name = draft.name.trim();

  const create = useMutation({
    mutationFn: () => {
      const body = formToCreate(draft, name);
      /* Blank instructions are **omitted**, not sent as `''`. The server fills
         in `_DEFAULT_INSTRUCTIONS` only for an absent field, so posting the
         empty string writes an agent with no system prompt at all — which is
         what the old inline form's `|| undefined` was guarding against. */
      if (!body.instructions?.trim()) delete body.instructions;
      return createAgent(body);
    },
    onSuccess: (agent: Agent) => {
      void queryClient.invalidateQueries({ queryKey: ['agents'] });
      toast(`Created “${agent.name}”.`, 'success');
      // `replace`, so Back from the detail page returns to the listing rather
      // than to a create form for an agent that now exists.
      navigate(`/agents/${agent.id}`, { replace: true });
    },
    onError: () => toast('Could not create this agent.', 'error'),
  });

  /* Typed-but-unsaved work is still work. `created` gates both guards off once
     the POST lands, or navigating away on success would prompt about the very
     form we just saved. */
  const dirty = !create.isSuccess && (name !== '' || draft.instructions.trim() !== '');
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  usePageHeader({ title: 'New Agent', icon: Bot, back: '/agents' });
  // Named rather than inline: the hero's own back control is a plain
  // `<Link>`, which the leave-guard context never sees, so it takes the
  // same function through `PageHeader`'s `back.onClick`.
  const guardLeave = dirty
    ? (event: React.MouseEvent) => {
        if (!window.confirm('Discard this agent?')) event.preventDefault();
      }
    : null;

  useLeaveGuard(guardLeave);

  return (
    <div className={DETAIL_PAGE_FRAME}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <PageHeader
          back={{ to: '/agents', label: 'Agents', onClick: guardLeave ?? undefined }}
          sticky
          title="New agent"
          lede="A job description, a model, and the tools and knowledge it may use. Only a name is required — everything else can change later."
          actions={
            /* `disabled` while nameless rather than absent, same as the detail
               page's Save: a primary that materialises once you type is a
               primary you cannot find before you type. */
            <Button
              disabled={name === '' || create.isPending}
              onClick={() => create.mutate()}
            >
              {create.isPending ? 'Creating…' : 'Create agent'}
            </Button>
          }
        />

        <div className="max-w-[760px]">
          <AgentConfigSections
            form={draft}
            set={set}
            toggle={toggle}
            attach={attach}
            picked={picked}
            catalogs={catalogs}
            variant="page"
          />
          {create.isError && (
            <p className="mt-4 text-sm text-danger-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
