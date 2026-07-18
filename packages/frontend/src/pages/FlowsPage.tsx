/**
 * /flows — the workflows list (P2.6): every draft in the workspace, newest
 * change first, plus the WS9 entry point ("New workflow" → choose pipeline
 * or crew → starter draft → straight into the canvas). P9.3 adds organization:
 * a folder/tag filter bar, folder + tag chips per row, and an Organize dialog
 * that files a flow and edits its tags (with inline tag/folder create).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { DialogShell, FIELD_CLASS } from '../components/ui/dialog-shell';
import { Input } from '../components/ui/input';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { api, ApiError } from '../lib/api';
import { createFlow, duplicateFlow, listFlows, type StudioFlow } from '../lib/flows';
import { relativeTime } from '../lib/format';
import {
  createFolder,
  createTag,
  listFolders,
  listTags,
  setFlowOrganization,
  type Folder,
  type Tag,
} from '../lib/organization';
import { downloadFlowExport } from '../lib/templates';

const TRIGGER_TYPE = 'tamtree.manual_trigger';
const AGENT_TYPE = 'tamtree.agent';

export type WorkflowKind = 'pipeline' | 'crew';

export function pipelineStarterDefinition(
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  const trigger = manifests.get(TRIGGER_TYPE);
  const nodes = trigger ? [newNodeInstance(trigger, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** WS9 crew journey: Agent root on a blank canvas — no trigger placeholder. */
export function crewStarterDefinition(manifests: Map<string, NodeManifest>): FlowDefinition {
  const agent = manifests.get(AGENT_TYPE);
  const nodes = agent ? [newNodeInstance(agent, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** @deprecated use pipelineStarterDefinition */
export const starterDefinition = pipelineStarterDefinition;

export function starterDefinitionFor(
  kind: WorkflowKind,
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  return kind === 'crew' ? crewStarterDefinition(manifests) : pipelineStarterDefinition(manifests);
}

/** Plain-language copy for an export refusal — 422 `secret_material_found`
 * means the flow's closure (prompts, skills, configs) carries secret-looking
 * text that must not leave the workspace in a package. */
export function exportErrorMessage(cause: unknown, flowName: string): string {
  if (cause instanceof ApiError && cause.code === 'secret_material_found') {
    const findings = Array.isArray(cause.detail) ? ` Found in: ${cause.detail.join('; ')}.` : '';
    return (
      `“${flowName}” can't be exported — it contains text that looks like a secret.` +
      `${findings} Move secrets into Credentials, then try again.`
    );
  }
  return cause instanceof Error ? cause.message : 'Could not export the workflow.';
}

/** Move-and-tag dialog: full-set assignment via PUT /api/flows/{id}/organization. */
function OrganizeDialog({
  flow,
  folders,
  tags,
  onClose,
}: {
  flow: StudioFlow;
  folders: Folder[];
  tags: Tag[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [folderId, setFolderId] = useState<string>(flow.folder_id ?? '');
  const [tagIds, setTagIds] = useState<string[]>(flow.tags.map((tag) => tag.id));
  const [newTag, setNewTag] = useState('');
  const [newFolder, setNewFolder] = useState('');

  const addTag = useMutation({
    mutationFn: () => createTag({ name: newTag.trim() }),
    onSuccess: (tag) => {
      setTagIds((current) => [...current, tag.id]);
      setNewTag('');
      void queryClient.invalidateQueries({ queryKey: ['tags'] });
    },
  });

  const addFolder = useMutation({
    mutationFn: () => createFolder({ name: newFolder.trim() }),
    onSuccess: (folder) => {
      setFolderId(folder.id);
      setNewFolder('');
      void queryClient.invalidateQueries({ queryKey: ['folders'] });
    },
  });

  const save = useMutation({
    mutationFn: () =>
      setFlowOrganization(flow.id, { folder_id: folderId || null, tag_ids: tagIds }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      onClose();
    },
  });

  const toggleTag = (id: string) =>
    setTagIds((current) =>
      current.includes(id) ? current.filter((tag) => tag !== id) : [...current, id],
    );

  return (
    <DialogShell
      title="Organize workflow"
      subtitle={`File “${flow.name}” into a folder and manage its tags.`}
      onClose={onClose}
    >
      <div className="space-y-5 px-5 py-4">
        <div>
          <label htmlFor="organize-folder" className="text-[13px] font-semibold text-ink">
            Folder
          </label>
          <select
            id="organize-folder"
            className={`${FIELD_CLASS} mt-1.5`}
            value={folderId}
            onChange={(event) => setFolderId(event.target.value)}
          >
            <option value="">No folder</option>
            {folders.map((folder) => (
              <option key={folder.id} value={folder.id}>
                {folder.name}
              </option>
            ))}
          </select>
          <form
            className="mt-2 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (newFolder.trim()) addFolder.mutate();
            }}
          >
            <Input
              aria-label="New folder name"
              placeholder="New folder…"
              value={newFolder}
              onChange={(event) => setNewFolder(event.target.value)}
            />
            <Button
              type="submit"
              variant="ghost"
              size="sm"
              disabled={addFolder.isPending || !newFolder.trim()}
            >
              Add
            </Button>
          </form>
        </div>

        <div>
          <p className="text-[13px] font-semibold text-ink">Tags</p>
          {tags.length === 0 && (
            <p className="mt-1.5 text-[12.5px] text-ink-3">No tags yet — create one below.</p>
          )}
          {tags.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {tags.map((tag) => {
                const on = tagIds.includes(tag.id);
                return (
                  <button
                    key={tag.id}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleTag(tag.id)}
                    className={`rounded-full border px-2.5 py-1 text-[12.5px] font-medium ${
                      on
                        ? 'border-brand bg-brand-soft text-brand-ink'
                        : 'border-hairline-2 text-ink-2 hover:bg-surface-2'
                    }`}
                  >
                    {tag.name}
                  </button>
                );
              })}
            </div>
          )}
          <form
            className="mt-2 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (newTag.trim()) addTag.mutate();
            }}
          >
            <Input
              aria-label="New tag name"
              placeholder="New tag…"
              value={newTag}
              onChange={(event) => setNewTag(event.target.value)}
            />
            <Button
              type="submit"
              variant="ghost"
              size="sm"
              disabled={addTag.isPending || !newTag.trim()}
            >
              Add tag
            </Button>
          </form>
          {addTag.isError && (
            <p className="mt-1 text-[12.5px] text-critical-ink">
              {addTag.error instanceof Error ? addTag.error.message : 'Could not create the tag.'}
            </p>
          )}
        </div>
      </div>
      <div className="flex items-center justify-end gap-2 border-t border-hairline px-5 py-3.5">
        {save.isError && (
          <p className="mr-auto text-[12.5px] text-critical-ink">
            {save.error instanceof Error ? save.error.message : 'Could not save.'}
          </p>
        )}
        <Button variant="ghost" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button size="sm" disabled={save.isPending} onClick={() => save.mutate()}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
      </div>
    </DialogShell>
  );
}

export function FlowsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [kind, setKind] = useState<WorkflowKind>('pipeline');
  const [folderFilter, setFolderFilter] = useState('');
  const [tagFilter, setTagFilter] = useState('');
  const [organizing, setOrganizing] = useState<StudioFlow | null>(null);

  const flows = useQuery({
    queryKey: ['flows', { folderId: folderFilter, tagId: tagFilter }],
    queryFn: () =>
      listFlows({ folderId: folderFilter || undefined, tagId: tagFilter || undefined }),
  });
  const folders = useQuery({ queryKey: ['folders'], queryFn: listFolders });
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags });
  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });

  const folderName = (id: string | null): string | null =>
    id ? (folders.data?.items.find((folder) => folder.id === id)?.name ?? null) : null;

  const create = useMutation({
    mutationFn: (workflowKind: WorkflowKind) => {
      const manifests = new Map(
        (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
      );
      const definition = starterDefinitionFor(workflowKind, manifests);
      return createFlow('Untitled workflow', definition, workflowKind);
    },
    onSuccess: (flow) => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${flow.id}/edit`);
    },
  });

  const [exportError, setExportError] = useState<string | null>(null);
  const exportFlow = useMutation({
    mutationFn: (flow: StudioFlow) => downloadFlowExport(flow.id),
    onMutate: () => setExportError(null),
    onError: (cause, flow) => setExportError(exportErrorMessage(cause, flow.name)),
  });

  const duplicate = useMutation({
    mutationFn: (flow: StudioFlow) => duplicateFlow(flow.id),
    onSuccess: (copy) => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${copy.id}/edit`);
    },
  });

  const openDialog = () => {
    setKind('pipeline');
    setDialogOpen(true);
  };

  const hasFilter = folderFilter !== '' || tagFilter !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Workflows</h1>
          <p className="mt-1 text-sm text-ink-3">
            Build a pipeline or crew on the canvas, test it, then publish it.
          </p>
        </div>
        <Button onClick={openDialog} disabled={create.isPending || !manifestsQuery.data}>
          New workflow
        </Button>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2.5">
        <div className="w-[180px]">
          <select
            aria-label="Filter by folder"
            className={FIELD_CLASS}
            value={folderFilter}
            onChange={(event) => setFolderFilter(event.target.value)}
          >
            <option value="">All folders</option>
            {(folders.data?.items ?? []).map((folder) => (
              <option key={folder.id} value={folder.id}>
                {folder.name}
              </option>
            ))}
          </select>
        </div>
        <div className="w-[180px]">
          <select
            aria-label="Filter by tag"
            className={FIELD_CLASS}
            value={tagFilter}
            onChange={(event) => setTagFilter(event.target.value)}
          >
            <option value="">All tags</option>
            {(tags.data?.items ?? []).map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tag.name}
              </option>
            ))}
          </select>
        </div>
        {hasFilter && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setFolderFilter('');
              setTagFilter('');
            }}
          >
            Clear filters
          </Button>
        )}
      </div>

      {exportError && <p className="mt-4 text-sm text-critical-ink">{exportError}</p>}

      {flows.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {flows.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your workflows — refresh to try again.
        </p>
      )}

      {flows.data && flows.data.items.length === 0 && !hasFilter && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No workflows yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Start from scratch, or{' '}
            <Link className="underline underline-offset-2 hover:text-ink" to="/templates">
              install a template
            </Link>
            .
          </p>
          <Button
            className="mt-4"
            variant="soft"
            onClick={openDialog}
            disabled={create.isPending || !manifestsQuery.data}
          >
            Create your first workflow
          </Button>
        </div>
      )}

      {flows.data && flows.data.items.length === 0 && hasFilter && (
        <p className="mt-6 text-sm text-ink-3">No workflows match these filters.</p>
      )}

      {flows.data && flows.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Type</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Folder &amp; tags</th>
                <th className="px-4.5 py-2.5 font-semibold">Last change</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {flows.data.items.map((flow) => (
                <tr
                  key={flow.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => void navigate(`/flows/${flow.id}/edit`)}
                >
                  <td className="px-4.5 py-3 font-medium text-ink">{flow.name}</td>
                  <td className="px-4.5 py-3">
                    <span
                      className={
                        flow.flow_type === 'crew'
                          ? 'rounded-full bg-brand-soft px-2 py-0.5 text-[12px] font-semibold text-brand-ink'
                          : 'rounded-full bg-running-soft px-2 py-0.5 text-[12px] font-semibold text-running-ink'
                      }
                    >
                      {flow.flow_type === 'crew' ? 'AI crew' : 'Step-by-step'}
                    </span>
                  </td>
                  <td className="px-4.5 py-3">
                    {flow.published_version > 0 ? (
                      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                        Published v{flow.published_version}
                      </span>
                    ) : (
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                        Draft
                      </span>
                    )}
                  </td>
                  <td className="px-4.5 py-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {folderName(flow.folder_id) && (
                        <span className="text-[12.5px] text-ink-2">
                          {folderName(flow.folder_id)}
                        </span>
                      )}
                      {flow.tags.map((tag) => (
                        <span
                          key={tag.id}
                          className="rounded-full bg-surface-2 px-2 py-0.5 text-[12px] font-medium text-ink-2"
                        >
                          {tag.name}
                        </span>
                      ))}
                      {!flow.folder_id && flow.tags.length === 0 && (
                        <span className="text-[12.5px] text-ink-3">—</span>
                      )}
                    </div>
                  </td>
                  <td className="px-4.5 py-3 text-ink-3">{relativeTime(flow.updated_at)}</td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={exportFlow.isPending && exportFlow.variables?.id === flow.id}
                      onClick={(event) => {
                        event.stopPropagation();
                        exportFlow.mutate(flow);
                      }}
                    >
                      {exportFlow.isPending && exportFlow.variables?.id === flow.id
                        ? 'Exporting…'
                        : 'Export'}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={duplicate.isPending && duplicate.variables?.id === flow.id}
                      onClick={(event) => {
                        event.stopPropagation();
                        duplicate.mutate(flow);
                      }}
                    >
                      {duplicate.isPending && duplicate.variables?.id === flow.id
                        ? 'Duplicating…'
                        : 'Duplicate'}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={(event) => {
                        event.stopPropagation();
                        setOrganizing(flow);
                      }}
                    >
                      Organize
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {organizing && (
        <OrganizeDialog
          flow={organizing}
          folders={folders.data?.items ?? []}
          tags={tags.data?.items ?? []}
          onClose={() => setOrganizing(null)}
        />
      )}

      {dialogOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
          role="presentation"
          onClick={() => setDialogOpen(false)}
        >
          <div
            role="dialog"
            aria-labelledby="new-workflow-title"
            className="w-full max-w-lg rounded border border-hairline bg-surface shadow-card"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b border-hairline px-5 py-4">
              <div>
                <h2 id="new-workflow-title" className="text-[15px] font-semibold text-ink">
                  New workflow
                </h2>
                <p className="mt-0.5 text-[13px] text-ink-3">You can change all of this later.</p>
              </div>
              <button
                type="button"
                className="text-ink-3 hover:text-ink"
                aria-label="Close"
                onClick={() => setDialogOpen(false)}
              >
                ✕
              </button>
            </div>
            <div className="space-y-4 px-5 py-4">
              <div>
                <p className="mb-2 text-[12.5px] font-semibold text-ink-2">How should it work?</p>
                <div className="grid gap-2">
                  <button
                    type="button"
                    className={`rounded border px-3.5 py-3 text-left transition-colors ${
                      kind === 'pipeline'
                        ? 'border-brand bg-brand-soft/40'
                        : 'border-hairline hover:bg-surface-2'
                    }`}
                    onClick={() => setKind('pipeline')}
                  >
                    <span className="block text-[13.5px] font-semibold text-ink">
                      Step by step
                    </span>
                    <span className="mt-1 block text-[12.5px] leading-snug text-ink-3">
                      Runs fixed steps in order — best for moving data, notifications, and syncs.
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`rounded border px-3.5 py-3 text-left transition-colors ${
                      kind === 'crew'
                        ? 'border-brand bg-brand-soft/40'
                        : 'border-hairline hover:bg-surface-2'
                    }`}
                    onClick={() => setKind('crew')}
                  >
                    <span className="block text-[13.5px] font-semibold text-ink">AI crew</span>
                    <span className="mt-1 block text-[12.5px] leading-snug text-ink-3">
                      An agent figures out the steps as it goes — best for chat, research, and
                      judgement calls.
                    </span>
                  </button>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 border-t border-hairline px-5 py-3.5">
              <p className="text-[12px] text-ink-3">Starts as a draft — nothing runs until you publish.</p>
              <span className="ml-auto" />
              <Button variant="ghost" size="sm" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button size="sm" disabled={create.isPending} onClick={() => create.mutate(kind)}>
                {create.isPending ? 'Creating…' : 'Create & open canvas'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
