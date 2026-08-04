/**
 * P11.1 the create-knowledge-base wizard — source first, settings second and
 * skippable.
 *
 * It replaces a modal that asked for a name, an embedding model and a vector
 * store before the user had told it a single thing about what they wanted to
 * put in. That order is backwards: everyone arriving here has a *corpus* in
 * mind — a folder, a docs site, a spreadsheet — and none of them have an
 * opinion about a distance metric yet.
 *
 * **The source tiles render from the extension inventory, and that is a
 * correctness fix rather than a modularity one.** An earlier draft hardcoded
 * "Upload files / A website / Google Drive / Amazon S3 / Server folder / An API
 * / Paste text". Every external-service source is now a separate connectors
 * subproject, so on a default install that list would advertise capabilities
 * nothing can serve — clicking "Google Drive" would reach a source that is not
 * registered. Rendering from `GET /api/extensions?family=knowledge_sources`
 * makes the wizard truthful about what is installed, and a connector appears in
 * it the day it is installed with no frontend change.
 *
 * Two options are intrinsic and are *not* extensions — uploading files and
 * pasting text both post straight to the documents endpoint with no source to
 * resolve — so they are added beside the inventory rather than faked into it.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileUp, Link2, Type } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { listExtensions } from '../../lib/extensions';
import {
  type DocumentCreate,
  createDocument,
  createKnowledgeBase,
  fileToDocument,
} from '../../lib/knowledge';
import { cn } from '../../lib/utils';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { useToast } from '../ui/toast';
import { Dropzone, type StagedFile } from '../upload/Dropzone';
import { EmbeddingProfileSelect, WORKSPACE_DEFAULT } from './EmbeddingProfileSelect';
import { StoragePicker, type StorageChoice } from './StoragePicker';

/**
 * What the built-in pipeline can actually parse (`parse_blocks`, P3.1).
 *
 * **Word is deliberately absent**, and P11.1 called this out: the pre-wizard
 * copy advertised "PDF/Word/MD/text" while no phase ever specified a `.docx`
 * parser. A dropzone that accepts a file the pipeline cannot read produces a
 * document that fails at ingest, which is a worse experience than not offering
 * it.
 */
const ACCEPT = '.pdf,.md,.markdown,.txt,.html,.htm,.json,.jsonl,.csv';
const ACCEPT_HINT = 'PDF, Markdown, text, HTML, JSON or CSV. Up to 25 MB each.';
const MAX_DOCUMENT_BYTES = 25 * 1024 * 1024;

/** The two options that are not extensions, because they resolve no source. */
type IntrinsicKind = 'upload' | 'text';

interface Tile {
  kind: string;
  title: string;
  description: string;
  intrinsic?: IntrinsicKind;
}

const INTRINSIC_TILES: Tile[] = [
  {
    kind: 'upload',
    title: 'Upload files',
    description: 'PDFs, Markdown, text, spreadsheets — from this computer.',
    intrinsic: 'upload',
  },
  {
    kind: 'text',
    title: 'Paste text',
    description: 'Type or paste something in directly.',
    intrinsic: 'text',
  },
];

/** A name suggested from what the user is indexing, so the field is rarely
 *  empty by the time they reach it. A URL's host is the best guess available;
 *  a file's name minus its extension is the next best. */
export function suggestName(kind: string, url: string, files: StagedFile[]): string {
  if (kind === 'url' || kind === 'crawl') {
    try {
      return new URL(url).hostname.replace(/^www\./, '');
    } catch {
      return '';
    }
  }
  if (kind === 'upload' && files.length > 0) {
    return files[0].file.name.replace(/\.[^.]+$/, '');
  }
  return '';
}

export function NewKnowledgeBaseWizard({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [kind, setKind] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [touchedName, setTouchedName] = useState(false);
  const [url, setUrl] = useState('');
  const [text, setText] = useState('');
  const [files, setFiles] = useState<StagedFile[]>([]);
  const [tuning, setTuning] = useState(false);
  const [embedProfile, setEmbedProfile] = useState(WORKSPACE_DEFAULT);
  const [storage, setStorage] = useState<StorageChoice>({
    vector_store: 'pgvector',
    vector_store_connection_id: null,
  });

  const sources = useQuery({
    queryKey: ['extensions', 'knowledge_sources'],
    queryFn: () => listExtensions('knowledge_sources'),
  });

  const tiles: Tile[] = useMemo(() => {
    const installed = (sources.data?.items ?? [])
      .filter((extension) => extension.enabled)
      .map((extension) => ({
        kind: extension.name,
        title: extension.manifest.display_name || extension.name,
        description: extension.manifest.description,
      }));
    return [...INTRINSIC_TILES, ...installed];
  }, [sources.data]);

  const selected = tiles.find((tile) => tile.kind === kind) ?? null;
  const suggested = suggestName(kind ?? '', url, files);
  const effectiveName = touchedName || name ? name : suggested;

  const pick = (next: string) => {
    setKind(next);
    // Only while the field is untouched: a name someone typed must never be
    // replaced by a guess drawn from what they picked afterwards.
    if (!touchedName) setName('');
  };

  /** What this wizard will enqueue once the base exists. Empty is allowed —
   *  a base with no documents yet is a perfectly ordinary thing to create. */
  const documents = async (): Promise<DocumentCreate[]> => {
    if (kind === 'upload') {
      return Promise.all(
        files.filter((entry) => entry.status === 'pending').map((entry) => fileToDocument(entry.file)),
      );
    }
    if (kind === 'text') {
      return text.trim() ? [{ source_kind: 'upload', text: text.trim(), filename: 'pasted.txt' }] : [];
    }
    if (kind === 'url' || kind === 'crawl') {
      return url.trim() ? [{ source_kind: kind, url: url.trim() }] : [];
    }
    // Every other source is configured on the detail page, where its manifest
    // can render its own params. The wizard's job was to create the base and
    // say what kind of thing goes in it.
    return [];
  };

  const create = useMutation({
    mutationFn: async () => {
      const kb = await createKnowledgeBase({
        name: effectiveName.trim(),
        embed_profile: embedProfile === WORKSPACE_DEFAULT ? '' : embedProfile,
        vector_store: storage.vector_store,
        vector_store_connection_id: storage.vector_store_connection_id,
      });
      // Documents after the base, in order, and failures are reported without
      // undoing the base: a knowledge base that exists with three of four
      // documents is recoverable from its own page, and one that silently
      // vanished because the fourth upload failed is not.
      const queued = await documents();
      let failed = 0;
      for (const document of queued) {
        try {
          await createDocument(kb.id, document);
        } catch {
          failed += 1;
        }
      }
      return { kb, queued: queued.length - failed, failed };
    },
    onSuccess: ({ kb, queued, failed }) => {
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      if (failed > 0) {
        toast(`Created “${kb.name}”, but ${failed} document(s) couldn’t be added.`, 'error');
      } else {
        toast(
          queued > 0
            ? `Created “${kb.name}” — indexing ${queued} document${queued === 1 ? '' : 's'}.`
            : `Created “${kb.name}”.`,
          'success',
        );
      }
      onClose();
      // Into the detail page, where P6.3's live progress is already running.
      navigate(`/knowledge/${kb.id}`);
    },
    onError: () => toast('Couldn’t create the knowledge base.', 'error'),
  });

  const canCreate = effectiveName.trim() !== '' && kind !== null && !create.isPending;

  return (
    <div className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card">
      {!selected ? (
        <>
          <h2 className="text-[13px] font-semibold text-ink">What’s going in?</h2>
          <p className="mt-0.5 text-xs text-ink-3">
            Pick where the content comes from. You can add more later.
          </p>
          {sources.isError && (
            <p className="mt-3 text-xs text-critical-ink">
              Couldn’t load the installed sources — upload and paste still work.
            </p>
          )}
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {tiles.map((tile) => (
              <button
                key={tile.kind}
                type="button"
                onClick={() => pick(tile.kind)}
                className="flex flex-col items-start gap-1 rounded border border-hairline-2 bg-canvas p-4 text-left hover:border-brand hover:bg-hover"
              >
                <span className="flex items-center gap-2 text-[13px] font-medium text-ink">
                  <TileIcon kind={tile.kind} />
                  {tile.title}
                </span>
                <span className="line-clamp-2 text-[11.5px] text-ink-3">{tile.description}</span>
              </button>
            ))}
          </div>
          <div className="mt-4 flex justify-end">
            <Button variant="ghost" size="sm" onClick={onClose}>
              Cancel
            </Button>
          </div>
        </>
      ) : (
        <>
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-[13px] font-semibold text-ink">{selected.title}</h2>
            <button
              type="button"
              className="text-[11.5px] text-brand hover:underline"
              onClick={() => setKind(null)}
            >
              Choose something else
            </button>
          </div>

          <div className="mt-4 grid gap-4">
            {selected.intrinsic === 'upload' && (
              <Dropzone
                staged={files}
                onAdd={(next) => setFiles((prev) => [...prev, ...next])}
                accept={ACCEPT}
                maxBytes={MAX_DOCUMENT_BYTES}
                hint={ACCEPT_HINT}
                label="Choose documents"
              />
            )}

            {selected.intrinsic === 'text' && (
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wizard-text">Content</Label>
                <textarea
                  id="wizard-text"
                  rows={6}
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  placeholder="Paste the text your agents should be able to answer from."
                  className={cn(
                    'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                    'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                  )}
                />
              </div>
            )}

            {(selected.kind === 'url' || selected.kind === 'crawl') && (
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wizard-url">Address</Label>
                <Input
                  id="wizard-url"
                  placeholder="https://docs.example.com/"
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                />
              </div>
            )}

            {!selected.intrinsic && selected.kind !== 'url' && selected.kind !== 'crawl' && (
              <p className="text-[11.5px] text-ink-3">
                You’ll set this source up on the knowledge base’s own page, where it can ask for
                exactly what it needs.
              </p>
            )}

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="wizard-name">Name</Label>
              <Input
                id="wizard-name"
                value={effectiveName}
                placeholder="Product handbook"
                onChange={(event) => {
                  setTouchedName(true);
                  setName(event.target.value);
                }}
              />
            </div>
          </div>

          <button
            type="button"
            className="mt-4 text-[11.5px] text-brand hover:underline"
            onClick={() => setTuning((open) => !open)}
            aria-expanded={tuning}
          >
            {tuning ? 'Hide settings' : 'How should it work?'}
          </button>

          {tuning && (
            <div className="mt-3 grid gap-4 rounded border border-hairline-2 bg-canvas p-4">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wizard-embed">Embedding model</Label>
                <EmbeddingProfileSelect
                  id="wizard-embed"
                  value={embedProfile}
                  onChange={setEmbedProfile}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label>Where the vectors live</Label>
                <StoragePicker value={storage} onChange={setStorage} idPrefix="wizard" />
              </div>
              <p className="text-[11px] text-ink-3">
                Everything else — how documents are split, how often they’re re-read, retrieval
                tuning — is on the knowledge base’s own page.
              </p>
            </div>
          )}

          <p className="mt-4 text-[11px] text-ink-3">
            Only agents you attach it to can see this content.
          </p>

          <div className="mt-3 flex items-center justify-end gap-2">
            <Button variant="ghost" size="sm" onClick={onClose}>
              Cancel
            </Button>
            <Button size="sm" disabled={!canCreate} onClick={() => create.mutate()}>
              {create.isPending ? 'Creating…' : 'Create knowledge base'}
            </Button>
          </div>
        </>
      )}
    </div>
  );
}

function TileIcon({ kind }: { kind: string }) {
  const Icon = kind === 'upload' ? FileUp : kind === 'text' ? Type : Link2;
  return <Icon className="h-4 w-4 text-ink-3" aria-hidden />;
}
