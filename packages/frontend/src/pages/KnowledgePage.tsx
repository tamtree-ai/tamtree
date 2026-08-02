/**
 * /knowledge — WS3 knowledge bases (P6.1): retrieval collections agents search
 * with the managed knowledge.search tool. This page lists the bases and creates
 * new ones; managing a base's documents and retrieval settings lives on its own
 * /knowledge/:id detail page.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { CountChip } from '../components/ui/count-chip';
import {
  EMPTY_KNOWLEDGE_BASE_FORM,
  KnowledgeBaseFields,
  knowledgeBaseFormCanSave,
} from '../components/create/KnowledgeBaseFields';
import { EntityCard } from '../components/ui/entity-card';
import { Modal } from '../components/ui/modal';
import {
  createKnowledgeBase,
  knowledgeBasesRefetchInterval,
  listKnowledgeBases,
} from '../lib/knowledge';

const FORM_ID = 'kb-form';

export function KnowledgePage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const kbs = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: listKnowledgeBases,
    // P6.3 (D-K6): the listing polls only while some KB is actually ingesting,
    // and stops as soon as they all settle — same rule as the detail page.
    refetchInterval: (query) => knowledgeBasesRefetchInterval(query.state.data?.items),
  });
  const [addingKb, setAddingKb] = useState(false);
  const [kbForm, setKbForm] = useState(EMPTY_KNOWLEDGE_BASE_FORM);

  const closeCreate = () => {
    setAddingKb(false);
    setKbForm(EMPTY_KNOWLEDGE_BASE_FORM);
  };

  const createKb = useMutation({
    mutationFn: () =>
      createKnowledgeBase({
        name: kbForm.name.trim(),
        description: kbForm.description.trim(),
        embed_profile: kbForm.embedProfile.trim(),
        vector_store: kbForm.vectorStore,
        vector_store_connection_id: kbForm.vectorStoreConnectionId,
      }),
    onSuccess: (kb) => {
      closeCreate();
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      navigate(`/knowledge/${kb.id}`);
    },
  });

  const items = kbs.data?.items ?? [];
  const canSaveKb = knowledgeBaseFormCanSave(kbForm);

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
            <Button type="submit" form={FORM_ID} disabled={!canSaveKb || createKb.isPending}>
              Create
            </Button>
          </>
        }
      >
        <KnowledgeBaseFields
          formId={FORM_ID}
          form={kbForm}
          onChange={setKbForm}
          onSubmit={() => createKb.mutate()}
          error={
            createKb.isError
              ? createKb.error instanceof Error
                ? createKb.error.message
                : 'Something went wrong.'
              : null
          }
        />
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
        <CardGrid className="mt-6">
          {items.map((kb) => (
            <EntityCard
              key={kb.id}
              to={`/knowledge/${kb.id}`}
              title={kb.name}
              description={kb.description || undefined}
              chips={
                <>
                  <CountChip count={kb.document_count} label={kb.document_count === 1 ? 'document' : 'documents'} />
                  <CountChip count={kb.chunk_count} label={kb.chunk_count === 1 ? 'chunk' : 'chunks'} />
                  {/* P6.3: activity leads, errors follow. A KB that is both
                      working and holding a past failure is best described by
                      what it is doing now — the failure is still there to see
                      once it settles. */}
                  {kb.active_document_count > 0 ? (
                    <span className="inline-flex items-center gap-1 text-[11px] text-running-ink">
                      <span className="size-1.5 animate-pulse rounded-full bg-running-ink" />
                      Updating
                    </span>
                  ) : (
                    kb.error_document_count > 0 && (
                      <span className="inline-flex items-center gap-1 text-[11px] text-critical-ink">
                        <span className="size-1.5 rounded-full bg-critical-ink" />
                        {kb.error_document_count} needs attention
                      </span>
                    )
                  )}
                </>
              }
            />
          ))}
        </CardGrid>
      )}
    </div>
  );
}
