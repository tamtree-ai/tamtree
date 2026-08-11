/**
 * /templates — P9.4 template gallery + import wizard (WS7/WS9,
 * demo/v2.0/templates.html). The gallery lists the packaged examples shipped
 * with the instance; "Import from file/URL" takes any §17.9 package. Both
 * paths run the same wizard: inspect (validation + security summary) →
 * mapping (bind credential/model slots to your own) → install as drafts.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { fieldClass, Input } from '../components/ui/input';
import { Modal } from '../components/ui/modal';
import { ApiError } from '../lib/api';
import { listCredentials } from '../lib/credentials';
import { relativeTime } from '../lib/format';
import { listModelProfiles } from '../lib/models';
import {
  fileToBase64,
  getInstall,
  grantsAreEmpty,
  importTemplate,
  inspectTemplate,
  listGallery,
  listInstalls,
  type TemplateGrants,
  type TemplateImportResult,
  type TemplateInspection,
  type TemplateInstallResource,
  type TemplateInstallSummary,
  type TemplateSource,
} from '../lib/templates';

function errorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof ApiError && cause.status !== 500) {
    const detail = Array.isArray(cause.detail) ? ` ${cause.detail.join('; ')}` : '';
    return `${cause.message}.${detail}`;
  }
  return fallback;
}

function SecurityNotes({ inspection }: { inspection: TemplateInspection }) {
  const { security } = inspection;
  const notes: string[] = [];
  if (security.skills_scanned_async.length > 0) {
    notes.push(
      `Skills (${security.skills_scanned_async.join(', ')}) are security-scanned after install and quarantined if anything looks off.`,
    );
  }
  if (security.code_nodes.length > 0) {
    notes.push(
      `Contains code steps (${security.code_nodes.join(', ')}) — review them before publishing.`,
    );
  }
  if (security.tools_expected.length > 0) {
    notes.push(
      `The original used tools (${security.tools_expected.join(', ')}); reconnect equivalents from Tools & MCP.`,
    );
  }
  if (security.policies_installed_as_advisory.length > 0) {
    notes.push(
      `Policies (${security.policies_installed_as_advisory.join(', ')}) install as advisory — promoting them is your call.`,
    );
  }
  if (notes.length === 0) return null;
  return (
    <div className="rounded border border-hairline bg-surface-2 px-3.5 py-3">
      <p className="text-[13px] font-semibold text-ink">Before you install</p>
      <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[12.5px] text-ink-2">
        {notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
    </div>
  );
}

/**
 * H9/D-H7: what this package will be able to do, derived server-side from its
 * specs. Endpoints first — where a package sends your data is *the* trust
 * decision, and the rest is detail beside it.
 */
function GrantsPanel({ grants }: { grants: TemplateGrants }) {
  return (
    <div className="rounded border border-warning bg-warning-surface px-3.5 py-3">
      <p className="text-[13px] font-semibold text-ink">Once installed, this package can</p>
      <ul className="mt-1.5 space-y-1.5 pl-0 text-[12.5px] text-ink-2">
        {grants.endpoints.map((endpoint) => (
          <li key={endpoint.host}>
            <span className="font-medium text-ink">Send data to {endpoint.host}</span>
            {endpoint.user_supplied && (
              <span className="text-ink-3"> — an address you supply during setup</span>
            )}
            <span className="block text-ink-3">for {endpoint.resources.join(', ')}</span>
          </li>
        ))}
        {grants.credentials.map((credential) => (
          <li key={credential.type}>
            <span className="font-medium text-ink">Use your {credential.type} credential</span>
            <span className="block text-ink-3">for {credential.resources.join(', ')}</span>
          </li>
        ))}
        {grants.adds.map((addition) => (
          <li key={`${addition.kind}/${addition.name}`}>
            <span className="font-medium text-ink">
              Add the {addition.kind} “{addition.name}”
            </span>
            <span className="text-ink-3"> (v{addition.version})</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ImportWizard({
  source,
  onClose,
  onViewPackage,
}: {
  source: TemplateSource;
  onClose: () => void;
  /** A5: closes the wizard and expands the new entry in the Installed
   *  packages section below, since there is no separate package-detail
   *  route to link to. */
  onViewPackage: (installId: string) => void;
}) {
  const [credentialMap, setCredentialMap] = useState<Record<string, string>>({});
  const [modelMap, setModelMap] = useState<Record<string, string>>({});
  const [installed, setInstalled] = useState<TemplateImportResult | null>(null);
  // H9: an explicit confirm, not a modal someone can dismiss past. Only asked
  // for when there is something to confirm.
  const [acknowledged, setAcknowledged] = useState(false);

  const inspection = useQuery({
    queryKey: ['template-inspect', source],
    queryFn: () => inspectTemplate(source),
    retry: false,
  });
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const queryClient = useQueryClient();

  const install = useMutation({
    mutationFn: () =>
      importTemplate(source, { credentials: credentialMap, models: modelMap }, acknowledged),
    onSuccess: (result) => {
      setInstalled(result);
      void queryClient.invalidateQueries({ queryKey: ['template-installs'] });
    },
  });

  const report = inspection.data;
  const needsAcknowledgement = report !== undefined && !grantsAreEmpty(report.grants);
  const allBound =
    report !== undefined &&
    report.credentials.every((slot) => credentialMap[slot.slot]) &&
    report.models.every((slot) => modelMap[slot.slot]) &&
    (!needsAcknowledgement || acknowledged);

  if (installed) {
    const flows = Object.entries(installed.flows);
    const counts = [
      [flows.length, 'workflow'],
      [Object.keys(installed.agents).length, 'agent'],
      [Object.keys(installed.skills).length, 'skill'],
      [Object.keys(installed.personas).length, 'persona'],
      [Object.keys(installed.knowledge_bases).length, 'knowledge base'],
    ]
      .filter(([count]) => (count as number) > 0)
      .map(([count, label]) => `${count} ${label}${(count as number) === 1 ? '' : 's'}`)
      .join(', ');
    return (
      <Modal
        isOpen
        onClose={onClose}
        title="Template installed"
        // R2-F-011/R3-F-007: a pipeline test-runs as a draft — publish gates
        // triggers and production chat, not test runs.
        description="Everything arrived as drafts — you can test them right away. Publish to turn on triggers and production chat."
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={() => onViewPackage(installed.install_id)}>
              View package
            </Button>
            <Button size="sm" onClick={onClose}>
              Done
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-[13px] text-ink-2">Installed {counts}.</p>
          <ul className="space-y-1.5">
            {flows.map(([slug, id]) => (
              <li key={id}>
                <Link
                  className="text-[13.5px] font-medium text-brand-ink underline-offset-2 hover:underline"
                  to={`/flows/${id}/edit`}
                >
                  Open “{slug}” on the canvas
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </Modal>
    );
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Import template"
      description="Review what's inside, connect it to your own credentials and models, then install."
      footer={
        <>
          {install.isError && (
            <p className="mr-auto self-center text-[12.5px] text-critical-ink">
              {errorMessage(install.error, 'Could not install the template.')}
            </p>
          )}
          {needsAcknowledgement && (
            <label className="mr-auto flex items-center gap-2 text-[12.5px] text-ink-2">
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(event) => setAcknowledged(event.target.checked)}
              />
              I understand what this package can do
            </label>
          )}
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button
            size="sm"
            disabled={!report || !allBound || install.isPending}
            onClick={() => install.mutate()}
          >
            {install.isPending ? 'Installing…' : 'Install as drafts'}
          </Button>
        </>
      }
    >
      <div className="max-h-[60vh] space-y-4 overflow-y-auto">
        {inspection.isLoading && <p className="text-sm text-ink-3">Checking the package…</p>}
        {inspection.isError && (
          <p className="text-sm text-critical-ink">
            {errorMessage(inspection.error, 'This package could not be read.')}
          </p>
        )}
        {report && (
          <>
            <div>
              <p className="text-[14px] font-semibold text-ink">
                {report.name}{' '}
                <span className="font-normal text-ink-3">v{report.version}</span>
              </p>
              {report.description && (
                <p className="mt-0.5 text-[12.5px] text-ink-3">{report.description}</p>
              )}
              <div className="mt-2 flex flex-wrap gap-1.5">
                {report.resources.map((resource) => (
                  <span
                    key={`${resource.kind}/${resource.name}`}
                    className="rounded-full bg-surface-2 px-2 py-0.5 text-[12px] text-ink-2"
                  >
                    {resource.kind}: {resource.display_name}
                  </span>
                ))}
              </div>
            </div>

            {needsAcknowledgement && report.grants && <GrantsPanel grants={report.grants} />}

            <SecurityNotes inspection={report} />

            {report.credentials.length > 0 && (
              <div>
                <p className="text-[13px] font-semibold text-ink">Connect credentials</p>
                {report.credentials.map((slot) => {
                  const matching = (credentials.data?.items ?? []).filter(
                    (credential) => credential.type === slot.type,
                  );
                  return (
                    <div key={slot.slot} className="mt-2">
                      <label
                        htmlFor={`cred-${slot.slot}`}
                        className="text-[12.5px] text-ink-2"
                      >
                        {slot.slot} <span className="text-ink-3">({slot.type})</span>
                      </label>
                      <select
                        id={`cred-${slot.slot}`}
                        className={`${fieldClass} mt-1`}
                        value={credentialMap[slot.slot] ?? ''}
                        onChange={(event) =>
                          setCredentialMap((current) => ({
                            ...current,
                            [slot.slot]: event.target.value,
                          }))
                        }
                      >
                        <option value="">Choose a credential…</option>
                        {matching.map((credential) => (
                          <option key={credential.id} value={credential.id}>
                            {credential.name}
                          </option>
                        ))}
                      </select>
                      {matching.length === 0 && (
                        <p className="mt-1 text-[12px] text-warning-ink">
                          No {slot.type} credential yet — add one under Credentials first.
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {report.models.length > 0 && (
              <div>
                <p className="text-[13px] font-semibold text-ink">Choose models</p>
                {report.models.map((slot) => (
                  <div key={slot.slot} className="mt-2">
                    <label htmlFor={`model-${slot.slot}`} className="text-[12.5px] text-ink-2">
                      {slot.slot} <span className="text-ink-3">({slot.capability})</span>
                    </label>
                    <select
                      id={`model-${slot.slot}`}
                      className={`${fieldClass} mt-1`}
                      value={modelMap[slot.slot] ?? ''}
                      onChange={(event) =>
                        setModelMap((current) => ({
                          ...current,
                          [slot.slot]: event.target.value,
                        }))
                      }
                    >
                      <option value="">Choose a model profile…</option>
                      {(profiles.data?.items ?? []).map((profile) => (
                        <option key={profile.id} value={profile.id}>
                          {profile.name}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </Modal>
  );
}

function ImportSourceDialog({
  onPick,
  onClose,
}: {
  onPick: (source: TemplateSource) => void;
  onClose: () => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState('');
  const [readError, setReadError] = useState(false);

  const pickFile = async (file: File) => {
    setReadError(false);
    try {
      onPick({ data_base64: await fileToBase64(file) });
    } catch {
      setReadError(true);
    }
  };

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Import a template"
      description="From a package file someone shared, or a link to one."
    >
      <div className="space-y-4">
        <div>
          <Button
            type="button"
            variant="soft"
            onClick={() => fileInput.current?.click()}
          >
            Choose a .zip file…
          </Button>
          <input
            ref={fileInput}
            type="file"
            accept=".zip,application/zip"
            className="hidden"
            aria-label="Template package file"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void pickFile(file);
            }}
          />
          {readError && (
            <p className="mt-1.5 text-[12.5px] text-critical-ink">
              Couldn’t read that file — is it a template zip?
            </p>
          )}
        </div>
        <form
          className="flex items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (url.trim()) onPick({ url: url.trim() });
          }}
        >
          <div className="flex flex-1 flex-col gap-1.5">
            <label htmlFor="template-url" className="text-[12.5px] font-medium text-ink-2">
              Or import from a URL
            </label>
            <Input
              id="template-url"
              placeholder="https://example.com/support-crew-template.zip"
              value={url}
              onChange={(event) => setUrl(event.target.value)}
            />
          </div>
          <Button type="submit" variant="ghost" disabled={!url.trim()}>
            Fetch
          </Button>
        </form>
      </div>
    </Modal>
  );
}

/** A5: the package a resource kind links to — `null` for a kind with no
 *  detail page of its own yet (a persona has only its list page; the two
 *  declarative-extension kinds get their home on the Extensions page, WS B,
 *  not built yet). */
const KIND_LINK: Record<string, ((resourceId: string) => string) | null> = {
  Flow: (id) => `/flows/${id}/edit`,
  Agent: (id) => `/agents/${id}`,
  Skill: (id) => `/skills/${id}`,
  Persona: null,
  KnowledgeBase: (id) => `/knowledge/${id}`,
  Policy: (id) => `/trust/policies/${id}`,
  KnowledgeSource: null,
  Node: null,
};

function sourceBadgeLabel(kind: TemplateInstallSummary['source_kind']): string {
  if (kind === 'gallery') return 'Gallery';
  if (kind === 'url') return 'URL';
  return 'File';
}

function InstallResourceRow({ resource }: { resource: TemplateInstallResource }) {
  const label = resource.exists ? (resource.display_name ?? resource.slug) : resource.slug;
  const linkTo = resource.exists ? KIND_LINK[resource.kind]?.(resource.resource_id) : undefined;
  return (
    <li className="flex items-center gap-2 py-1 text-[12.5px]">
      <span className="w-28 shrink-0 text-ink-3">{resource.kind}</span>
      {linkTo ? (
        <Link
          to={linkTo}
          className="text-brand-ink underline-offset-2 hover:underline"
        >
          {label}
        </Link>
      ) : (
        <span className={resource.exists ? 'text-ink-2' : 'text-ink-3 line-through'}>{label}</span>
      )}
      {!resource.exists && (
        <span className="rounded-full bg-surface-2 px-1.5 py-0.5 text-[11px] text-ink-3">
          deleted
        </span>
      )}
    </li>
  );
}

function InstallRow({
  install,
  expanded,
  onToggle,
}: {
  install: TemplateInstallSummary;
  expanded: boolean;
  onToggle: () => void;
}) {
  const detail = useQuery({
    queryKey: ['template-install', install.id],
    queryFn: () => getInstall(install.id),
    enabled: expanded,
  });

  return (
    <li className="border-b border-hairline last:border-b-0">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={expanded}
        className="flex w-full items-center gap-3 px-4.5 py-3 text-left hover:bg-surface-2"
      >
        <span className="min-w-0 flex-1 truncate text-[13.5px] font-medium text-ink">
          {install.package_name}{' '}
          <span className="font-normal text-ink-3">v{install.package_version}</span>
        </span>
        <span className="shrink-0 rounded-full bg-surface-2 px-2 py-0.5 text-[11.5px] text-ink-2">
          {sourceBadgeLabel(install.source_kind)}
        </span>
        <span className="w-20 shrink-0 text-right text-[12px] text-ink-3">
          {relativeTime(install.created_at)}
        </span>
        <span className="w-28 shrink-0 truncate text-right text-[12px] text-ink-3">
          {install.imported_by_name ?? 'Unknown'}
        </span>
        <span className="w-20 shrink-0 text-right text-[12px] tabular-nums text-ink-3">
          {install.resource_count} {install.resource_count === 1 ? 'resource' : 'resources'}
        </span>
        <ChevronDown
          aria-hidden
          className={`h-4 w-4 shrink-0 text-ink-3 transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>
      {expanded && (
        <div className="border-t border-hairline bg-surface-2 px-4.5 py-3">
          {detail.isLoading && <p className="text-[12.5px] text-ink-3">Loading…</p>}
          {detail.isError && (
            <p className="text-[12.5px] text-critical-ink">
              Couldn’t load this package’s resources.
            </p>
          )}
          {detail.data && (
            <ul>
              {detail.data.resources.map((resource) => (
                <InstallResourceRow key={`${resource.kind}/${resource.slug}`} resource={resource} />
              ))}
            </ul>
          )}
        </div>
      )}
    </li>
  );
}

/** A5: what each import created — above the gallery, since what you already
 *  have reads before what you could add. Renders nothing on a workspace with
 *  no installs, so a fresh workspace sees today's page unchanged. */
function InstalledPackages({
  highlightInstallId,
}: {
  /** Set right after an install, to land it pre-expanded — see the wizard's
   *  "View package" action, which is the only way to reach this without
   *  reading the whole list. */
  highlightInstallId: string | null;
}) {
  const installs = useQuery({ queryKey: ['template-installs'], queryFn: listInstalls });
  const [expandedId, setExpandedId] = useState<string | null>(highlightInstallId);
  useEffect(() => {
    if (highlightInstallId) setExpandedId(highlightInstallId);
  }, [highlightInstallId]);

  // A failed fetch must not read as "no installs" — that's a fact worth
  // showing, distinct from staying silent for a genuinely empty workspace.
  if (installs.isError) {
    return (
      <div className="mb-8">
        <h2 className="text-[14px] font-semibold text-ink">Installed packages</h2>
        <p className="mt-3 text-sm text-critical-ink">Couldn’t load your installed packages.</p>
      </div>
    );
  }

  const items = installs.data?.items ?? [];
  if (items.length === 0) return null;

  return (
    <div className="mb-8">
      <h2 className="text-[14px] font-semibold text-ink">Installed packages</h2>
      <div className="mt-3 overflow-hidden rounded border border-hairline bg-surface shadow-card">
        <ul>
          {items.map((install) => (
            <InstallRow
              key={install.id}
              install={install}
              expanded={expandedId === install.id}
              onToggle={() => setExpandedId((current) => (current === install.id ? null : install.id))}
            />
          ))}
        </ul>
      </div>
    </div>
  );
}

export function TemplatesPage() {
  const gallery = useQuery({ queryKey: ['template-gallery'], queryFn: listGallery });
  const [picking, setPicking] = useState(false);
  const [source, setSource] = useState<TemplateSource | null>(null);
  const [highlightInstallId, setHighlightInstallId] = useState<string | null>(null);

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Templates</h1>
          <p className="mt-1 text-sm text-ink-3">
            Ready-made setups — install one, connect your own credentials and models, then make
            it yours. Everything arrives as drafts.
          </p>
        </div>
        <Button onClick={() => setPicking(true)}>Import from file or URL</Button>
      </div>

      <InstalledPackages highlightInstallId={highlightInstallId} />

      {gallery.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {gallery.isError && (
        <p className="mt-6 text-sm text-critical-ink">Couldn’t load the gallery.</p>
      )}
      {gallery.data && gallery.data.items.length === 0 && (
        <p className="mt-6 text-sm text-ink-3">
          No packaged templates on this instance yet — import one from a file or URL.
        </p>
      )}
      {gallery.data && gallery.data.items.length > 0 && (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {gallery.data.items.map((entry) => (
            <div
              key={entry.name}
              className="flex flex-col rounded border border-hairline bg-surface p-5 shadow-card"
            >
              <div className="flex items-baseline justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-ink">{entry.name}</h2>
                <span className="text-[12px] text-ink-3">v{entry.version}</span>
              </div>
              <p className="mt-1.5 flex-1 text-[13px] text-ink-2">{entry.description}</p>
              <div className="mt-4">
                <Button
                  variant="soft"
                  size="sm"
                  onClick={() => setSource({ gallery: entry.name })}
                >
                  Install
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {picking && (
        <ImportSourceDialog
          onClose={() => setPicking(false)}
          onPick={(picked) => {
            setPicking(false);
            setSource(picked);
          }}
        />
      )}
      {source && (
        <ImportWizard
          source={source}
          onClose={() => setSource(null)}
          onViewPackage={(installId) => {
            setHighlightInstallId(installId);
            setSource(null);
          }}
        />
      )}
    </div>
  );
}
