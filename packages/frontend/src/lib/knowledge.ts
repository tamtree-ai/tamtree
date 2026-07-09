/**
 * Knowledge bases API mirrors (P6.1): `/api/knowledge-bases` CRUD plus per-KB
 * documents + ingestion controls. Field names match the server's Pydantic
 * models — the JSON is the contract.
 */

import { api } from './api';

export interface KnowledgeBase {
  id: string;
  name: string;
  description: string;
  embed_profile: string;
  embed_dim: number;
  chunk_target_tokens: number;
  chunk_overlap_pct: number;
  retriever_mode: string;
  vector_store: string;
  document_count: number;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeBaseCreate {
  name: string;
  description?: string;
  embed_profile?: string;
  retriever_mode?: string;
  vector_store?: string;
}

export interface VectorStoreOption {
  name: string;
  native_hybrid: boolean;
  native_keyword: boolean;
}

export interface KbDocument {
  id: string;
  kb_id: string;
  source_kind: string;
  uri: string;
  mime_type: string;
  status: string;
  error: string;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentCreate {
  source_kind: 'url' | 'upload';
  url?: string;
  text?: string;
  filename?: string;
  mime_type?: string;
}

export const listKnowledgeBases = () =>
  api<{ items: KnowledgeBase[] }>('/api/knowledge-bases');

export const listVectorStores = () =>
  api<{ items: VectorStoreOption[] }>('/api/vector-stores');

export const createKnowledgeBase = (body: KnowledgeBaseCreate) =>
  api<KnowledgeBase>('/api/knowledge-bases', { method: 'POST', body });

export const deleteKnowledgeBase = (id: string) =>
  api<void>(`/api/knowledge-bases/${id}`, { method: 'DELETE' });

export const listDocuments = (kbId: string) =>
  api<{ items: KbDocument[] }>(`/api/knowledge-bases/${kbId}/documents`);

export const createDocument = (kbId: string, body: DocumentCreate) =>
  api<KbDocument>(`/api/knowledge-bases/${kbId}/documents`, { method: 'POST', body });

export const reingestDocument = (kbId: string, docId: string) =>
  api<KbDocument>(`/api/knowledge-bases/${kbId}/documents/${docId}/reingest`, {
    method: 'POST',
  });

export const deleteDocument = (kbId: string, docId: string) =>
  api<void>(`/api/knowledge-bases/${kbId}/documents/${docId}`, { method: 'DELETE' });

export const reindexKnowledgeBase = (kbId: string) =>
  api<{ items: KbDocument[] }>(`/api/knowledge-bases/${kbId}/reindex`, { method: 'POST' });

/** Plain-language ingestion status badge copy (WS3: no raw enum values). */
export const DOCUMENT_STATUS_LABEL: Record<string, string> = {
  pending: 'Queued',
  ingesting: 'Processing',
  ready: 'Ready',
  error: 'Failed',
};

export function documentStatusLabel(status: string): string {
  return DOCUMENT_STATUS_LABEL[status] ?? status;
}

/** Plain-language vector-store names (WS3: no raw adapter identifiers). */
export const VECTOR_STORE_LABEL: Record<string, string> = {
  pgvector: 'Built-in (pgvector)',
  qdrant: 'Qdrant',
};

export function vectorStoreLabel(name: string): string {
  return VECTOR_STORE_LABEL[name] ?? name;
}
