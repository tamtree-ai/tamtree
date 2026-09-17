/**
 * /templates/:source/:name — one catalog entry on its own page (A7a, catalog
 * spec §6, `08` §6). `TemplateCard`'s `to` has pointed here since A6; this is
 * the route landing it. Read-only by construction: nothing on a catalog entry
 * is owned by this workspace until it is installed, so there is no form, no
 * Save, no delete — the one action is Install, reusing the same `ImportWizard`
 * the card's pinned button opens.
 *
 * The readme renders through `ReadmeMarkdown` (A7b), which maps a closed
 * markdown AST onto React elements and builds no markup string — so this page
 * gained rendered structure without the app gaining a
 * `dangerouslySetInnerHTML` call. See `lib/readme-markdown.ts` for why that is
 * the shape rather than a sanitiser.
 */

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileText, LayoutTemplate, ScrollText } from 'lucide-react';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';

import {
  Button,
  DETAIL_COLUMN,
  DETAIL_GRID,
  DETAIL_PAGE_FRAME_STICKY,
  DETAIL_PAGE_WRAPPER,
  DETAIL_RAIL_SCROLLING,
  EmptyState,
  IdentityTile,
  MetaBar,
  PageHeader,
  Section,
  Skeleton,
  StatusDot,
  TagList,
} from '../components/ui';
import { ImportWizard } from '../components/templates/ImportWizard';
import { ReadmeMarkdown } from '../components/templates/ReadmeMarkdown';
import { TemplateCover } from '../components/TemplateCover';
import { usePageHeader } from '../layouts/AppShell';
import { categoryLabel, readinessLabel, readinessTone } from '../lib/template-card';
import { getCatalogEntry, type TemplateSource } from '../lib/templates';
import { TemplateRail } from './TemplateRail';

export function TemplateDetailPage() {
  const { source = '', name = '' } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [installSource, setInstallSource] = useState<TemplateSource | null>(null);

  const entry = useQuery({
    queryKey: ['template', source, name],
    queryFn: () => getCatalogEntry(source, name),
    retry: false,
  });

  usePageHeader({ title: 'Template', icon: LayoutTemplate, back: '/templates' });

  if (entry.isLoading) return <TemplateDetailSkeleton />;

  const record = entry.data ?? null;
  if (entry.isError || !record) {
    return (
      <div className={DETAIL_PAGE_FRAME_STICKY}>
        <div className={DETAIL_PAGE_WRAPPER}>
          <EmptyState
            title="This template no longer exists."
            detail="It may have been removed from the catalog, or the link may be wrong."
            action={
              <Button className="mt-4" variant="secondary" onClick={() => navigate('/templates')}>
                Back to templates
              </Button>
            }
          />
        </div>
      </div>
    );
  }

  return (
    <div className={DETAIL_PAGE_FRAME_STICKY}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <PageHeader
          sticky
          back={{ to: '/templates', label: 'Templates' }}
          eyebrow={
            <MetaBar
              items={[
                <StatusDot
                  key="readiness"
                  tone={readinessTone(record.readiness)}
                  label={readinessLabel(record.readiness)}
                />,
                categoryLabel(record.category),
                `v${record.version}`,
              ]}
            />
          }
          title={
            <span className="flex items-center gap-3">
              <IdentityTile id={record.id} label={record.title} />
              {record.title}
            </span>
          }
          lede={
            record.summary ||
            record.description || <span className="text-ink-3 italic">No description yet</span>
          }
          actions={
            <Button
              icon={<Download className="h-4 w-4" aria-hidden />}
              onClick={() => setInstallSource({ gallery: record.name })}
            >
              Install
            </Button>
          }
        />

        <div className={DETAIL_GRID}>
          <div className={DETAIL_COLUMN}>
            <Section
              density="page"
              icon={LayoutTemplate}
              title="Preview"
              description="A schematic of what this template builds — every step it wires together, generated from the package itself."
            >
              <div className="overflow-hidden rounded-b bg-surface-2" style={{ height: 220 }}>
                <TemplateCover
                  entry={{
                    id: record.id,
                    name: record.name,
                    title: record.title,
                    category: record.category,
                    integrations: record.integrations,
                    shape: record.shape,
                  }}
                  width={760}
                  height={220}
                />
              </div>
            </Section>

            <Section
              density="page"
              icon={FileText}
              title="About"
              description="What this package does and what it connects to."
            >
              <div className="flex flex-col gap-4 p-5">
                <p className="text-sm text-ink-2">
                  {record.description || <span className="text-ink-3 italic">No description yet.</span>}
                </p>
                {record.integrations.length > 0 && (
                  <div>
                    <div className="mb-1.5 text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">
                      Integrations
                    </div>
                    <TagList tags={record.integrations} />
                  </div>
                )}
                {record.tags.length > 0 && (
                  <div>
                    <div className="mb-1.5 text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">Tags</div>
                    <TagList tags={record.tags} />
                  </div>
                )}
              </div>
            </Section>

            {record.readme && (
              <Section
                density="page"
                icon={ScrollText}
                title="Readme"
                description="The package's own notes, as the author wrote them."
              >
                <div className="max-h-[480px] overflow-y-auto p-5">
                  <ReadmeMarkdown source={record.readme} />
                </div>
              </Section>
            )}
          </div>

          <div className={DETAIL_RAIL_SCROLLING}>
            <TemplateRail entry={record} />
          </div>
        </div>
      </div>

      {installSource && (
        <ImportWizard
          source={installSource}
          onClose={() => setInstallSource(null)}
          onViewPackage={() => {
            setInstallSource(null);
            void queryClient.invalidateQueries({ queryKey: ['template-catalog'] });
            navigate('/templates');
          }}
        />
      )}
    </div>
  );
}

function TemplateDetailSkeleton() {
  return (
    <div className={DETAIL_PAGE_FRAME_STICKY}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <Skeleton className="h-9 w-64" />
        <div className={DETAIL_GRID}>
          <div className={DETAIL_COLUMN}>
            <Skeleton className="h-56 w-full" />
            <Skeleton className="h-40 w-full" />
          </div>
          <div className={DETAIL_RAIL_SCROLLING}>
            <Skeleton className="h-40 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        </div>
      </div>
    </div>
  );
}
