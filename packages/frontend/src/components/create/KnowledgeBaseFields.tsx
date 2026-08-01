/**
 * The knowledge-base create form's fields (task 2.4) — lifted out of
 * `KnowledgePage`'s inline `Modal` so the page and `NewKnowledgeBaseDrawer`
 * render identical inputs. Owns the `<form>` element; the caller's own
 * submit button references it via `form={formId}`.
 */

import { useQuery } from '@tanstack/react-query';

import { listVectorStores, vectorStoreLabel } from '../../lib/knowledge';
import { EmbeddingProfileSelect, WORKSPACE_DEFAULT } from '../knowledge/EmbeddingProfileSelect';
import { Input } from '../ui/input';
import { Label } from '../ui/label';

export interface KnowledgeBaseFormState {
  name: string;
  description: string;
  embedProfile: string;
  vectorStore: string;
}

export const EMPTY_KNOWLEDGE_BASE_FORM: KnowledgeBaseFormState = {
  name: '',
  description: '',
  embedProfile: '',
  vectorStore: 'pgvector',
};

export function knowledgeBaseFormCanSave(form: KnowledgeBaseFormState): boolean {
  return form.name.trim() !== '';
}

export function KnowledgeBaseFields({
  formId,
  form,
  onChange,
  onSubmit,
  error,
}: {
  formId: string;
  form: KnowledgeBaseFormState;
  onChange: (form: KnowledgeBaseFormState) => void;
  onSubmit: () => void;
  error?: string | null;
}) {
  const stores = useQuery({ queryKey: ['vector-stores'], queryFn: listVectorStores });

  return (
    <form
      id={formId}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="grid gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-name`}>Name</Label>
          <Input
            id={`${formId}-name`}
            autoFocus
            placeholder="e.g. Employee handbook"
            value={form.name}
            onChange={(event) => onChange({ ...form, name: event.target.value })}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-profile`}>Embedding model</Label>
          <EmbeddingProfileSelect
            id={`${formId}-profile`}
            value={form.embedProfile}
            // P5.1: the sentinel is a UI value, never a stored one — the API
            // reads `''` as "use the workspace default".
            onChange={(value) =>
              onChange({ ...form, embedProfile: value === WORKSPACE_DEFAULT ? '' : value })
            }
          />
          <p className="text-[11px] text-ink-3">
            Turns your documents into vectors. It cannot be changed later without re-indexing.
          </p>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-store`}>Storage</Label>
          <select
            id={`${formId}-store`}
            className="rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
            value={form.vectorStore}
            onChange={(event) => onChange({ ...form, vectorStore: event.target.value })}
          >
            {(stores.data?.items ?? []).map((store) => (
              <option key={store.name} value={store.name}>
                {vectorStoreLabel(store.name)}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-desc`}>Description</Label>
          <Input
            id={`${formId}-desc`}
            placeholder="What’s in this knowledge base?"
            value={form.description}
            onChange={(event) => onChange({ ...form, description: event.target.value })}
          />
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-critical-ink">{error}</p>}
    </form>
  );
}
