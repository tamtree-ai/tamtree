/**
 * /knowledge/new — the create-knowledge-base form, on its own page.
 *
 * It is `NewKnowledgeBaseWizard` (P11.1) moved out of the listing, which is
 * where it had been rendering: a bordered box that unfolded above the stat
 * strip, the toolbar, the tabs and the grid, so the source tiles you were
 * choosing between shared a scroll with the collection you were adding to, and
 * the primary that opened it read "Cancel" while it was open. Nothing about it
 * had a URL, so "start a knowledge base" was not a thing you could link to.
 *
 * **The wizard's own order is kept, because it was right.** Source first,
 * settings second and skippable: everyone arriving here has a *corpus* in mind
 * — a folder, a docs site, a spreadsheet — and none of them have an opinion
 * about a distance metric yet. What changes is the frame around it. The two
 * steps are `Section`s, "How should it work?" is the benchmark's collapsed
 * Advanced `Disclosure` rather than a hand-rolled toggle, and Create is pinned
 * in the sticky hero instead of trailing the form.
 *
 * **The source tiles still render from the extension inventory**, and that is a
 * correctness property rather than a modularity one: every external-service
 * source is a separate connectors subproject, so a hardcoded list would
 * advertise capabilities a default install cannot serve. Uploading files and
 * pasting text are intrinsic — they post straight to the documents endpoint
 * with no source to resolve — so they are added beside the inventory rather
 * than faked into it.
 *
 * No `StickyActionBar`: nothing is saved to be dirty against.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Compass, FileUp, Link2, Settings2, Type, Workflow } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import {
  Button,
  DETAIL_COLUMN,
  DETAIL_GRID,
  DETAIL_PAGE_FRAME,
  DETAIL_PAGE_WRAPPER,
  DETAIL_RAIL_SCROLLING,
  Disclosure,
  Field,
  Input,
  Notice,
  Section,
  Textarea,
  PageHeader,
  useToast,
} from '../components/ui';
import {
  EmbeddingProfileSelect,
  WORKSPACE_DEFAULT,
} from '../components/knowledge/EmbeddingProfileSelect';
import { PipelineSettings, type PipelineDraft } from '../components/knowledge/PipelineSettings';
import {
  NO_PROVIDER,
  ProviderPicker,
  providerConfigOf,
  type ProviderChoice,
} from '../components/knowledge/ProviderPicker';
import { StoragePicker, type StorageChoice } from '../components/knowledge/StoragePicker';
import { Dropzone, type StagedFile } from '../components/upload/Dropzone';
import { useLeaveGuard, usePageHeader } from '../layouts/AppShell';
import { listExtensions, type ExtensionFamily } from '../lib/extensions';
import {
  USE_CASES,
  missingFor,
  presetFor,
  type Installed,
} from '../lib/knowledgeUseCases';
import { cn } from '../lib/utils';
import { builtinHead, listModelCollections } from '../lib/model-collections';
import {
  DOCUMENT_UPLOAD_ACCEPT,
  DOCUMENT_UPLOAD_ACCEPT_HINT,
  MAX_DOCUMENT_UPLOAD_BYTES,
  type DocumentCreate,
  createDocument,
  createKnowledgeBase,
  DEFAULT_PIPELINE,
  DEFAULT_QUERY_PIPELINE,
  fileToDocument,
  storedPipeline,
  storedQueryPipeline,
  type KnowledgeBase,
} from '../lib/knowledge';
import { KnowledgeIndexedWithEmpty } from './KnowledgeRail';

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

const INTRINSIC_KINDS = new Set(INTRINSIC_TILES.map((tile) => tile.kind));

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

export function KnowledgeNewPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [kind, setKind] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [touchedName, setTouchedName] = useState(false);
  const [url, setUrl] = useState('');
  const [text, setText] = useState('');
  const [files, setFiles] = useState<StagedFile[]>([]);
  const [embedProfile, setEmbedProfile] = useState(WORKSPACE_DEFAULT);
  const [touchedEmbed, setTouchedEmbed] = useState(false);
  // ADR D1: no default store — the person connects one before creating.
  const [storage, setStorage] = useState<StorageChoice>({
    vector_store: '',
    vector_store_connection_id: null,
  });

  const sources = useQuery({
    queryKey: ['extensions', 'knowledge_sources'],
    queryFn: () => listExtensions('knowledge_sources'),
  });

  // F1: what the knowledge is for, where it lives, and how it is prepared.
  // A card is a preset over the next two answers, never a lock on them.
  const [useCase, setUseCase] = useState<string | null>(null);
  const [backing, setBacking] = useState<'vector_store' | 'provider'>('vector_store');
  const [providerChoice, setProviderChoice] = useState<ProviderChoice>(NO_PROVIDER);
  const [pipelineDraft, setPipelineDraft] = useState<PipelineDraft>({
    pipeline: DEFAULT_PIPELINE,
    query: DEFAULT_QUERY_PIPELINE,
  });
  const family = (name: ExtensionFamily) => ({
    queryKey: ['extensions', name],
    queryFn: () => listExtensions(name),
  });
  const parsers = useQuery(family('document_parsers'));
  const enrichers = useQuery(family('chunk_enrichers'));
  const transforms = useQuery(family('query_transforms'));
  const providers = useQuery(family('knowledge_providers'));
  const installed: Installed = {
    document_parsers: parsers.data?.items ?? [],
    chunk_enrichers: enrichers.data?.items ?? [],
    query_transforms: transforms.data?.items ?? [],
    knowledge_providers: providers.data?.items ?? [],
  };
  const chooseUseCase = (id: string) => {
    const card = USE_CASES.find((entry) => entry.id === id);
    if (!card) return;
    const preset = presetFor(card, installed);
    setUseCase(id);
    setBacking(preset.backing);
    setPipelineDraft({ pipeline: preset.pipeline, query: preset.query });
    if (preset.backing === 'provider') {
      setProviderChoice({ ...NO_PROVIDER, provider: preset.provider });
    }
  };
  const chosenProvider = (providers.data?.items ?? []).find(
    (extension) => extension.name === providerChoice.provider,
  );
  // A provider that does not take documents from Tamtree fills itself: the
  // "What's going in?" step does not apply (O5).
  const takesDocuments =
    backing === 'vector_store' || Boolean(chosenProvider?.capabilities?.ingest);
  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
  });

  /* The Embedding collection's head — the model this base *would* embed with if
     the field were left blank, because that is what `resolve_builtin` returns
     on the server. */
  const embedHead = builtinHead(collections.data?.items, 'embedding');

  /**
   * Pre-fill from the Embedding collection, and write it out as a concrete
   * profile name (D10).
   *
   * A knowledge base is pinned from birth. Leaving the field blank would make
   * it re-resolve the collection on every ingest and every query, and a
   * collection's head is designed to move (D2) — so a reorder made months later
   * for the composer's sake would silently re-point this base's queries at a
   * model whose vectors live in an unrelated space. Index-side that is caught
   * loudly; query-side `knowledge_retrieval` has no drift guard and returns
   * plausible nonsense (D7). Copying the answer down at creation removes the
   * coupling rather than mitigating it.
   *
   * It only ever fires while the field is untouched, and only over the initial
   * blank: someone who deliberately chooses "Workspace default" keeps it, and a
   * collection that is empty or missing leaves the blank alone — the server's
   * own fallback still resolves it, so a blank field is a working field.
   */
  useEffect(() => {
    if (touchedEmbed || !embedHead) return;
    setEmbedProfile((current) => (current === WORKSPACE_DEFAULT ? embedHead.name : current));
  }, [touchedEmbed, embedHead]);

  const tiles: Tile[] = useMemo(() => {
    const installed = (sources.data?.items ?? [])
      .filter((extension) => extension.enabled)
      /* The intrinsic tiles win over an inventory entry of the same kind. The
         `upload` source is registered as a knowledge source too (it is what the
         ingest resolves a document's `content_ref` through), and it manifests
         as "File upload" — so the picker showed that beside the intrinsic
         "Upload files", two tiles for one thing sharing a React key, of which
         only the intrinsic one opens the dropzone. The other sent you to the
         base's own page to configure a source that takes no configuration. */
      .filter((extension) => !INTRINSIC_KINDS.has(extension.name))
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

  /** What this page will enqueue once the base exists. Empty is allowed — a
   *  base with no documents yet is a perfectly ordinary thing to create. */
  const documents = async (): Promise<DocumentCreate[]> => {
    if (kind === 'upload') {
      return Promise.all(
        files
          .filter((entry) => entry.status === 'pending')
          .map((entry) => fileToDocument(entry.file)),
      );
    }
    if (kind === 'text') {
      return text.trim()
        ? [{ source_kind: 'upload', text: text.trim(), filename: 'pasted.txt' }]
        : [];
    }
    if (kind === 'url' || kind === 'crawl') {
      return url.trim() ? [{ source_kind: kind, url: url.trim() }] : [];
    }
    // Every other source is configured on the detail page, where its manifest
    // can render its own params. This page's job was to create the base and
    // say what kind of thing goes in it.
    return [];
  };

  const create = useMutation({
    mutationFn: async () => {
      const kb = await createKnowledgeBase({
        name: effectiveName.trim(),
        embed_profile: embedProfile === WORKSPACE_DEFAULT ? '' : embedProfile,
        ...(backing === 'provider'
          ? {
              backing: 'provider' as const,
              provider: providerChoice.provider,
              provider_config: providerConfigOf(providerChoice),
            }
          : {
              backing: 'vector_store' as const,
              vector_store_connection_id: storage.vector_store_connection_id,
            }),
        pipeline: backing === 'provider' ? null : storedPipeline(pipelineDraft.pipeline),
        query_pipeline: storedQueryPipeline(pipelineDraft.query),
      });
      // Documents after the base, in order, and failures are reported without
      // undoing the base: a knowledge base that exists with three of four
      // documents is recoverable from its own page, and one that silently
      // vanished because the fourth upload failed is not.
      const queued = takesDocuments ? await documents() : [];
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
      // `replace`, so Back from the detail page returns to the listing rather
      // than to a create form for a base that now exists. Into the detail page,
      // where P6.3's live progress is already running.
      navigate(`/knowledge/${kb.id}`, { replace: true });
    },
    onError: () => toast('Couldn’t create the knowledge base.', 'error'),
  });

  // ADR D1: a knowledge base needs somewhere to live before it can exist.
  const hasHome =
    backing === 'provider'
      ? providerChoice.provider !== null
      : storage.vector_store_connection_id !== null;
  const canCreate =
    effectiveName.trim() !== '' &&
    (kind !== null || !takesDocuments) &&
    hasHome &&
    !create.isPending;

  /* Picking a source is a decision; staged files and typed text are work. Both
     count as something to lose. */
  const dirty =
    !create.isSuccess &&
    (kind !== null || effectiveName.trim() !== '' || text.trim() !== '' || files.length > 0);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  usePageHeader({ title: 'New Knowledge Base', icon: BookOpen, back: '/knowledge' });
  const guardLeave = dirty
    ? (event: React.MouseEvent) => {
        if (!window.confirm('Discard this knowledge base?')) event.preventDefault();
      }
    : null;
  useLeaveGuard(guardLeave);

  return (
    <div className={DETAIL_PAGE_FRAME}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <PageHeader
          sticky
          back={{ to: '/knowledge', label: 'Knowledge', onClick: guardLeave ?? undefined }}
          title="New knowledge base"
          lede="A collection your agents can search to answer from your own documents."
          docs="user-guide/agents-and-ai/knowledge-bases"
          actions={
            <Button disabled={!canCreate} onClick={() => create.mutate()}>
              {create.isPending ? 'Creating…' : 'Create knowledge base'}
            </Button>
          }
        />

        <div className={DETAIL_GRID}>
          <div className={DETAIL_COLUMN}>
            <Section
              density="page"
              icon={Compass}
              title="What is this knowledge for?"
              description="Pick the closest fit and we’ll set it up for that. You can change everything it picks."
            >
              <div className="grid gap-2 p-5 sm:grid-cols-2" data-testid="use-cases">
                {USE_CASES.map((card) => {
                  const missing = missingFor(card, installed);
                  const offered = missing.length === 0;
                  return (
                    <div
                      key={card.id}
                      className={cn(
                        'flex flex-col gap-1 rounded border p-3',
                        useCase === card.id
                          ? 'border-brand bg-surface'
                          : 'border-line-2 bg-nested',
                        !offered && 'opacity-80',
                      )}
                    >
                      <button
                        type="button"
                        disabled={!offered}
                        aria-pressed={useCase === card.id}
                        onClick={() => chooseUseCase(card.id)}
                        className="flex flex-col items-start gap-0.5 text-left disabled:cursor-not-allowed"
                      >
                        <span className="text-sm font-medium text-ink">{card.title}</span>
                        <span className="text-xs text-ink-3">{card.description}</span>
                      </button>
                      {!offered && (
                        <span className="text-xs text-ink-3">
                          Needs {missing.map((need) => need.label).join(' and ')}.{' '}
                          <Link to="/extensions" className="text-brand hover:underline">
                            Install from Extensions
                          </Link>
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            </Section>

            {takesDocuments && (
              <>
            <Section
              density="page"
              icon={FileUp}
              title="What’s going in?"
              description="Pick where the content comes from. You can add more later, and from other sources."
              actions={
                selected && (
                  <Button variant="ghost" size="sm" onClick={() => setKind(null)}>
                    Choose something else
                  </Button>
                )
              }
            >
              <div className="p-5">
                {sources.isError && (
                  <Notice
                    tone="warn"
                    title="Couldn’t load the installed sources"
                    className="mb-4"
                  >
                    Upload and paste still work.
                  </Notice>
                )}

                {!selected ? (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {tiles.map((tile) => (
                      <button
                        key={tile.kind}
                        type="button"
                        onClick={() => pick(tile.kind)}
                        className="flex flex-col items-start gap-1 rounded-md border border-line-2 bg-nested p-4 text-left hover:border-brand hover:bg-hover"
                      >
                        <span className="flex items-center gap-2 text-sm font-medium text-ink">
                          <TileIcon kind={tile.kind} />
                          {tile.title}
                        </span>
                        <span className="line-clamp-2 text-xs text-ink-3">{tile.description}</span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="flex flex-col gap-4">
                    <p className="flex items-center gap-2 text-sm font-medium text-ink">
                      <TileIcon kind={selected.kind} />
                      {selected.title}
                    </p>

                    {selected.intrinsic === 'upload' && (
                      <Dropzone
                        staged={files}
                        onAdd={(next) => setFiles((prev) => [...prev, ...next])}
                        accept={DOCUMENT_UPLOAD_ACCEPT}
                        maxBytes={MAX_DOCUMENT_UPLOAD_BYTES}
                        hint={DOCUMENT_UPLOAD_ACCEPT_HINT}
                        label="Choose documents"
                      />
                    )}

                    {selected.intrinsic === 'text' && (
                      <Field htmlFor="kb-text" label="Content">
                        {(field) => (
                          <Textarea
                            {...field}
                            rows={8}
                            value={text}
                            onChange={(event) => setText(event.target.value)}
                            placeholder="Paste the text your agents should be able to answer from."
                          />
                        )}
                      </Field>
                    )}

                    {(selected.kind === 'url' || selected.kind === 'crawl') && (
                      <Field htmlFor="kb-url" label="Address">
                        {(field) => (
                          <Input
                            {...field}
                            placeholder="https://docs.example.com/"
                            value={url}
                            onChange={(event) => setUrl(event.target.value)}
                          />
                        )}
                      </Field>
                    )}

                    {!selected.intrinsic &&
                      selected.kind !== 'url' &&
                      selected.kind !== 'crawl' && (
                        <p className="text-sm text-ink-2">
                          You’ll set this source up on the knowledge base’s own page, where it can
                          ask for exactly what it needs.
                        </p>
                      )}

                    <Field
                      htmlFor="kb-name"
                      label="Name"
                      hint="Suggested from what you’re indexing until you type your own."
                    >
                      {(field) => (
                        <Input
                          {...field}
                          value={effectiveName}
                          placeholder="Product handbook"
                          onChange={(event) => {
                            setTouchedName(true);
                            setName(event.target.value);
                          }}
                        />
                      )}
                    </Field>

                    <p className="text-xs text-ink-3">
                      Only agents you attach it to can see this content.
                    </p>
                  </div>
                )}
              </div>
            </Section>
              </>
            )}

            {/* ADR D1: where the knowledge lives is a decision, not plumbing —
                there is no built-in store, so it sits in the open, and Create
                waits for it. */}
            <Section
              density="page"
              icon={Settings2}
              title="Where should it live?"
              description="Your knowledge is kept only in a store you connect, or by a provider that keeps it for you. Tamtree keeps no copy."
            >
              <div className="flex flex-col gap-3 p-5">
                <div className="flex gap-2" role="radiogroup" aria-label="Where it lives">
                  {(
                    [
                      ['vector_store', 'A vector store you connect'],
                      ['provider', 'A knowledge provider'],
                    ] as const
                  ).map(([value, text]) => (
                    <button
                      key={value}
                      type="button"
                      role="radio"
                      aria-checked={backing === value}
                      onClick={() => setBacking(value)}
                      className={cn(
                        'rounded-btn border px-3 py-1.5 text-sm',
                        backing === value
                          ? 'border-brand bg-surface text-ink'
                          : 'border-line-2 text-ink-2 hover:border-line-strong',
                      )}
                    >
                      {text}
                    </button>
                  ))}
                </div>
                {backing === 'vector_store' ? (
                  <StoragePicker value={storage} onChange={setStorage} idPrefix="kb" />
                ) : (
                  <ProviderPicker value={providerChoice} onChange={setProviderChoice} />
                )}
                {/* The name normally sits with what is going in; a provider
                    that fills itself skips that step, so it is asked here. */}
                {!takesDocuments && (
                  <Field htmlFor="kb-name" label="Name">
                    {(field) => (
                      <Input
                        {...field}
                        value={effectiveName}
                        placeholder="Product handbook"
                        onChange={(event) => {
                          setTouchedName(true);
                          setName(event.target.value);
                        }}
                      />
                    )}
                  </Field>
                )}
              </div>
            </Section>

            <Section
              density="page"
              icon={Workflow}
              title="How should we prepare it?"
              description="The stages each document goes through, and what happens to a question before it is searched. A card above fills these in; change anything."
            >
              <div className="p-5">
                <PipelineSettings
                  kb={
                    {
                      id: 'new',
                      backing,
                      vector_store: storage.vector_store,
                      provider: providerChoice.provider,
                      embed_profile: embedProfile === WORKSPACE_DEFAULT ? '' : embedProfile,
                      last_synced_at: null,
                    } as KnowledgeBase
                  }
                  value={pipelineDraft}
                  onChange={setPipelineDraft}
                />
              </div>
            </Section>

            {/* Advanced last and collapsed, the way the benchmark asks: plumbing
                must not compete with the decision above it, and must not be
                hidden on another page either. */}
            <Disclosure
              icon={Settings2}
              title="How should it work?"
              description="You usually don’t need to touch these."
            >
              <Section
                density="compact"
                icon={Settings2}
                title="Indexing"
                description="How your documents are turned into something searchable, and where the result is kept. Everything else — how documents are split, how often they’re re-read, retrieval tuning — is on the knowledge base’s own page."
              >
                <div className="flex flex-col gap-4 p-5">
                  <Field
                    htmlFor="kb-embed"
                    label="Embedding model"
                    hint={
                      embedHead && embedProfile === embedHead.name && !touchedEmbed
                        ? 'From the Embedding collection. It is copied here, not followed — reordering that collection later won’t move this base.'
                        : 'Fixed once documents are indexed — changing it later means re-indexing.'
                    }
                  >
                    <EmbeddingProfileSelect
                      id="kb-embed"
                      value={embedProfile}
                      onChange={(next) => {
                        setTouchedEmbed(true);
                        setEmbedProfile(next);
                      }}
                    />
                  </Field>
                </div>
              </Section>
            </Disclosure>
          </div>

          <div className={DETAIL_RAIL_SCROLLING}>
            <KnowledgeIndexedWithEmpty
              modelLabel={embedProfile === WORKSPACE_DEFAULT ? 'Workspace default' : embedProfile}
              storeLabel={storage.vector_store || 'Not chosen yet'}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

function TileIcon({ kind }: { kind: string }) {
  const Icon = kind === 'upload' ? FileUp : kind === 'text' ? Type : Link2;
  return <Icon className="h-4 w-4 text-ink-3" aria-hidden />;
}
