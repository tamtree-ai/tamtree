/**
 * The knowledge-base create form's fields (task 2.4) — lifted out of
 * `KnowledgePage`'s inline `Modal` so the page and `NewKnowledgeBaseDrawer`
 * render identical inputs. Owns the `<form>` element; the caller's own
 * submit button references it via `form={formId}`.
 */


import { StoragePicker } from '../knowledge/StoragePicker';
import { EmbeddingProfileSelect, WORKSPACE_DEFAULT } from '../knowledge/EmbeddingProfileSelect';
import { Input } from '../ui/input';
import { Label } from '../ui/label';

export interface KnowledgeBaseFormState {
  name: string;
  description: string;
  embedProfile: string;
  vectorStore: string;
  /** P8.1: the connection chosen, or null for the built-in store. */
  vectorStoreConnectionId: string | null;
}

export const EMPTY_KNOWLEDGE_BASE_FORM: KnowledgeBaseFormState = {
  name: '',
  description: '',
  embedProfile: '',
  // The built-in store, named the way the server names it. Not read from the
  // inventory: a default has to exist before the inventory has answered, and
  // this is the one the server would have used anyway.
  vectorStore: 'pgvector',
  vectorStoreConnectionId: null,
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
          {/* P8.2 (D-K12): rendered from the extension inventory, so a store
              installed as a plugin appears here with no change to this file.
              The <select> it replaces read from a two-entry map of vendor
              names — the frontend half of what BC5 forbids. */}
          <StoragePicker
            value={{
              vector_store: form.vectorStore,
              vector_store_connection_id: form.vectorStoreConnectionId ?? null,
            }}
            onChange={(next) =>
              onChange({
                ...form,
                vectorStore: next.vector_store,
                vectorStoreConnectionId: next.vector_store_connection_id,
              })
            }
            idPrefix={formId}
          />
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
