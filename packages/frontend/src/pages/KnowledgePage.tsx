/**
 * /knowledge — WS3 knowledge bases (P6.1): retrieval collections agents search
 * with the managed knowledge.search tool. This page lists the bases and creates
 * new ones; managing a base's documents and retrieval settings lives on its own
 * /knowledge/:id detail page.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Modal } from '../components/ui/modal';
import {
  createKnowledgeBase,
  listKnowledgeBases,
  listVectorStores,
  vectorStoreLabel,
} from '../lib/knowledge';

const EMPTY_KB = { name: '', description: '', embedProfile: '', vectorStore: 'pgvector' };

export function KnowledgePage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const kbs = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });
  const stores = useQuery({ queryKey: ['vector-stores'], queryFn: listVectorStores });
  const [addingKb, setAddingKb] = useState(false);
  const [kbForm, setKbForm] = useState(EMPTY_KB);

  const closeCreate = () => {
    setAddingKb(false);
    setKbForm(EMPTY_KB);
  };

  const createKb = useMutation({
    mutationFn: () =>
      createKnowledgeBase({
        name: kbForm.name.trim(),
        description: kbForm.description.trim(),
        embed_profile: kbForm.embedProfile.trim(),
        vector_store: kbForm.vectorStore,
      }),
    onSuccess: (kb) => {
      closeCreate();
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      navigate(`/knowledge/${kb.id}`);
    },
  });

  const items = kbs.data?.items ?? [];
  const canSaveKb = kbForm.name.trim() !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Knowledge</h1>
          <p className="mt-1 text-sm text-ink-3">
            Collections your agents can search — add documents, and they’re chunked and indexed
            for retrieval.
          </p>
        </div>
        <Button onClick={() => setAddingKb(true)}>New knowledge base</Button>
      </div>

      <Modal
        isOpen={addingKb}
        onClose={closeCreate}
        title="New knowledge base"
        description="Documents your agents can answer from — add them once it’s created."
        footer={
          <>
            <Button variant="ghost" onClick={closeCreate}>
              Cancel
            </Button>
            <Button type="submit" form="kb-form" disabled={!canSaveKb || createKb.isPending}>
              Create
            </Button>
          </>
        }
      >
        <form
          id="kb-form"
          onSubmit={(event) => {
            event.preventDefault();
            createKb.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-name">Name</Label>
              <Input
                id="kb-name"
                autoFocus
                placeholder="e.g. Employee handbook"
                value={kbForm.name}
                onChange={(event) => setKbForm({ ...kbForm, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-profile">Embedding model</Label>
              <Input
                id="kb-profile"
                placeholder="Model profile (blank = workspace default)"
                value={kbForm.embedProfile}
                onChange={(event) => setKbForm({ ...kbForm, embedProfile: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-store">Storage</Label>
              <select
                id="kb-store"
                className="rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
                value={kbForm.vectorStore}
                onChange={(event) => setKbForm({ ...kbForm, vectorStore: event.target.value })}
              >
                {(stores.data?.items ?? []).map((store) => (
                  <option key={store.name} value={store.name}>
                    {vectorStoreLabel(store.name)}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-desc">Description</Label>
              <Input
                id="kb-desc"
                placeholder="What’s in this knowledge base?"
                value={kbForm.description}
                onChange={(event) => setKbForm({ ...kbForm, description: event.target.value })}
              />
            </div>
          </div>
          {createKb.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {createKb.error instanceof Error ? createKb.error.message : 'Something went wrong.'}
            </p>
          )}
        </form>
      </Modal>

      {kbs.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {kbs.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your knowledge bases — refresh to try again.
        </p>
      )}

      {kbs.data && items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No knowledge bases yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Create one and add documents your agents can retrieve from.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAddingKb(true)}>
            Create your first knowledge base
          </Button>
        </div>
      )}

      {items.length > 0 && (
        <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((kb) => (
            <li key={kb.id}>
              <Link
                to={`/knowledge/${kb.id}`}
                className="block rounded border border-hairline bg-surface px-4 py-3 shadow-card transition hover:border-hairline-2"
              >
                <div className="font-medium text-ink">{kb.name}</div>
                {kb.description && (
                  <div className="mt-0.5 line-clamp-2 text-xs text-ink-3">{kb.description}</div>
                )}
                <div className="mt-2 text-xs text-ink-3">
                  {kb.document_count} document{kb.document_count === 1 ? '' : 's'} ·{' '}
                  {kb.chunk_count} chunk{kb.chunk_count === 1 ? '' : 's'}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
