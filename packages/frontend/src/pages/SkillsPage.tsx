/**
 * /skills — WS3 reusable prompt modules (P4.8, rebuilt for the skills v1.1
 * workstream, T7). A skill is a SKILL.md document: frontmatter naming it and
 * saying when to use it, plus a markdown body of instructions. Everything
 * written or imported here is safety-checked before an agent can attach it.
 *
 * Composed onto the shared listing primitives (IA11 — nothing here is
 * hand-rolled): shell header + lede, stat strip, toolbar, tabs, and one
 * `visibleSkills` array feeding both the card and table renderers, so the two
 * views can never disagree about which skills match the current filters.
 *
 * The list query polls while any skill is still being checked
 * (`anyScanPending`): the async rescan usually lands within seconds, and
 * "Checking…" should resolve without the user reaching for refresh. It stops
 * the moment nothing is pending — this is a settling list, not a live feed,
 * and a permanent 5s poll on a page nobody is watching is waste.
 *
 * Create takes a name and a description only. The body is the detail page's
 * job: creating lands you where you configure, and a two-field form is what
 * the listing shape asks for.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Download,
  LayoutGrid,
  MoreVertical,
  Pin,
  Plus,
  ShieldCheck,
  Sparkles,
  Table2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { SkillImportDialog } from '../components/skills/SkillImportDialog';
import { SkillStatusBadge, UpdateAvailableChip } from '../components/skills/SkillStatusBadge';
import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { ConfirmDialog } from '../components/ui/confirm-dialog';
import { CountChip } from '../components/ui/count-chip';
import { EmptyState } from '../components/ui/empty-state';
import { EntityCard } from '../components/ui/entity-card';
import { FilterChip } from '../components/ui/filter-chip';
import { Identifier } from '../components/ui/identifier';
import { IdentityTile } from '../components/ui/identity-tile';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui/menu';
import { Notice } from '../components/ui/notice';
import { Skeleton } from '../components/ui/skeleton';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { useToast } from '../components/ui/toast';
import { ViewToggle } from '../components/ui/view-toggle';
import { usePageHeader } from '../layouts/AppShell';
import { ApiError } from '../lib/api';
import { formatTimestamp } from '../lib/format';
import { usePinned } from '../lib/pinned';
import {
  anyScanPending,
  attachmentLabel,
  hasUpdateAvailable,
  matchesSkillFilter,
  matchesSkillSearch,
  provenanceLabel,
  skillAttentionTone,
  SKILL_FILTER_OPTIONS,
  type SkillFilter,
} from '../lib/skill-card';
import { createSkill, deleteSkill, listSkills, type Skill } from '../lib/skills';
import { skillScaffold } from '../lib/skillmd';
import { cn } from '../lib/utils';

type ViewMode = 'cards' | 'table';

const VIEW_KEY = 'tamtree.skills.view';

function storedView(): ViewMode {
  try {
    const value = localStorage.getItem(VIEW_KEY);
    return value === 'cards' || value === 'table' ? value : 'cards';
  } catch {
    return 'cards';
  }
}

function persistView(view: ViewMode) {
  try {
    localStorage.setItem(VIEW_KEY, view);
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

const VIEW_OPTIONS: { value: ViewMode; label: string; icon: typeof LayoutGrid }[] = [
  { value: 'cards', label: 'Cards', icon: LayoutGrid },
  { value: 'table', label: 'Table', icon: Table2 },
];

/** How often the list re-checks while a scan is outstanding. */
const SCAN_POLL_MS = 5000;

const EMPTY_FORM = { name: '', description: '' };

const nf = new Intl.NumberFormat('en-US');
const THIRTY_DAYS_MS = 30 * 24 * 60 * 60 * 1000;
const SEVEN_DAYS_MS = 7 * 24 * 60 * 60 * 1000;

type SourceFilter = 'all' | 'inline' | 'git' | 'generated' | 'imported';

const SOURCE_OPTIONS: { value: SourceFilter; label: string }[] = [
  { value: 'all', label: 'Any source' },
  { value: 'inline', label: 'Written here' },
  { value: 'git', label: 'From Git' },
  { value: 'generated', label: 'AI-generated' },
  { value: 'imported', label: 'Uploaded or pasted' },
];

function matchesSource(skill: Skill, source: SourceFilter): boolean {
  const kind = skill.source?.kind ?? 'inline';
  switch (source) {
    case 'all':
      return true;
    case 'inline':
      return kind === 'inline' || kind === 'template';
    case 'git':
      return kind === 'git';
    case 'generated':
      return kind === 'generated';
    case 'imported':
      return kind === 'upload' || kind === 'paste';
  }
}

type TabKey = 'all' | 'attention' | 'updated' | 'unattached';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'attention', label: 'Needs attention' },
  { key: 'updated', label: 'Recently updated' },
  { key: 'unattached', label: 'Not attached' },
];

function matchesTab(skill: Skill, tab: TabKey): boolean {
  switch (tab) {
    case 'all':
      return true;
    case 'attention':
      return (
        skill.scan_status === 'quarantined' ||
        skill.scan_findings.some((finding) => finding.severity === 'warn') ||
        hasUpdateAvailable(skill)
      );
    case 'updated':
      return Date.now() - new Date(skill.updated_at).getTime() <= SEVEN_DAYS_MS;
    case 'unattached':
      return skill.attached_agents === 0;
  }
}

type SortKey = 'name' | 'updated' | 'attached';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name' },
  { value: 'updated', label: 'Recently updated' },
  { value: 'attached', label: 'Most attached' },
];

/** The one action-menu surface for both views, so they can't drift. */
function SkillActionsMenu({
  skill,
  pinned,
  onOpen,
  onTogglePin,
  onRemove,
  removing,
  triggerClassName,
}: {
  skill: Skill;
  pinned: boolean;
  onOpen: () => void;
  onTogglePin: () => void;
  onRemove: () => void;
  removing: boolean;
  triggerClassName?: string;
}) {
  return (
    <Menu>
      <MenuTrigger asChild>
        <button
          type="button"
          aria-label={`Actions for ${skill.name}`}
          className={
            triggerClassName ??
            'rounded-[8px] bg-surface p-1.5 text-ink-3 shadow-card hover:bg-hover hover:text-ink'
          }
        >
          <MoreVertical size={15} aria-hidden />
        </button>
      </MenuTrigger>
      <MenuContent align="end">
        <MenuItem onSelect={onOpen}>Open</MenuItem>
        <MenuItem onSelect={onTogglePin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuSeparator />
        <MenuItem danger disabled={removing} onSelect={onRemove}>
          Remove
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

function PinToggle({
  skill,
  pinned,
  onToggle,
}: {
  skill: Skill;
  pinned: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={pinned}
      aria-label={pinned ? `Unpin ${skill.name}` : `Pin ${skill.name}`}
      onClick={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onToggle();
      }}
      className={cn(
        'rounded-[8px] bg-surface p-1.5 shadow-card transition-opacity hover:bg-hover',
        pinned
          ? 'text-brand opacity-100'
          : 'text-ink-3 opacity-0 hover:text-ink group-hover:opacity-100 group-focus-within:opacity-100',
      )}
    >
      <Pin size={15} aria-hidden fill={pinned ? 'currentColor' : 'none'} />
    </button>
  );
}

function SkillCard({
  skill,
  pinned,
  onTogglePin,
  onRemove,
  removing,
}: {
  skill: Skill;
  pinned: boolean;
  onTogglePin: () => void;
  onRemove: () => void;
  removing: boolean;
}) {
  const navigate = useNavigate();
  const tone = skillAttentionTone(skill);
  const provenance = provenanceLabel(skill.source);
  const blocking = skill.scan_findings.filter((finding) => finding.severity === 'block').length;
  /* A warn finding tints the card border (`skillAttentionTone`), and a tint on
     its own is not a signal (TC-D9) — so the count says so in words too. */
  const cautions = skill.scan_findings.filter((finding) => finding.severity === 'warn').length;

  return (
    <EntityCard
      to={`/skills/${skill.id}`}
      tone={tone}
      leading={
        <IdentityTile
          id={skill.id}
          label={skill.name}
          tone={tone === 'neutral' ? undefined : 'warning'}
        />
      }
      title={skill.name}
      badge={<Identifier>v{skill.version}</Identifier>}
      description={
        skill.description ? (
          skill.description
        ) : (
          <span className="italic">No description yet</span>
        )
      }
      chips={
        <>
          <SkillStatusBadge status={skill.scan_status} size="xs" />
          {hasUpdateAvailable(skill) && <UpdateAvailableChip size="xs" />}
          {blocking > 0 ? (
            <CountChip
              count={blocking}
              label={blocking === 1 ? 'problem found' : 'problems found'}
              tone="warning"
            />
          ) : (
            cautions > 0 && <CountChip count={cautions} label="to look at" tone="warning" />
          )}
        </>
      }
      footer={
        <>
          <span className="truncate">{provenance ?? 'Written here'}</span>
          <span className="shrink-0 tabular-nums">{attachmentLabel(skill.attached_agents)}</span>
        </>
      }
      pin={<PinToggle skill={skill} pinned={pinned} onToggle={onTogglePin} />}
      actions={
        <SkillActionsMenu
          skill={skill}
          pinned={pinned}
          onOpen={() => navigate(`/skills/${skill.id}`)}
          onTogglePin={onTogglePin}
          onRemove={onRemove}
          removing={removing}
        />
      }
    />
  );
}

function SkillsTable({
  skills,
  pinned,
  onTogglePin,
  onRemove,
  removingId,
}: {
  skills: Skill[];
  pinned: Set<string>;
  onTogglePin: (id: string) => void;
  onRemove: (skill: Skill) => void;
  removingId: string | undefined;
}) {
  const navigate = useNavigate();
  return (
    <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] tracking-wide text-ink-3 uppercase">
            <th className="px-4.5 py-2.5 font-semibold">Name</th>
            <th className="px-4.5 py-2.5 font-semibold">Description</th>
            <th className="px-4.5 py-2.5 font-semibold">Source</th>
            <th className="px-4.5 py-2.5 font-semibold">Safety</th>
            <th className="px-4.5 py-2.5 font-semibold">Version</th>
            <th className="px-4.5 py-2.5 font-semibold">Updated</th>
            <th className="px-4.5 py-2.5" />
          </tr>
        </thead>
        <tbody>
          {skills.map((skill) => (
            <tr
              key={skill.id}
              className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
              onClick={() => navigate(`/skills/${skill.id}`)}
            >
              <td className="px-4.5 py-3 font-medium text-ink">
                <div className="flex items-center gap-2.5">
                  <IdentityTile id={skill.id} label={skill.name} size="sm" />
                  <span className="truncate">{skill.name}</span>
                  {pinned.has(skill.id) && (
                    <>
                      <Pin
                        size={13}
                        aria-hidden
                        fill="currentColor"
                        className="shrink-0 text-brand"
                      />
                      <span className="sr-only">Pinned</span>
                    </>
                  )}
                </div>
              </td>
              <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">
                {skill.description || <span className="italic">No description yet</span>}
              </td>
              <td className="px-4.5 py-3 text-ink-2">
                {provenanceLabel(skill.source) ?? 'Written here'}
              </td>
              <td className="px-4.5 py-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <SkillStatusBadge status={skill.scan_status} size="xs" />
                  {hasUpdateAvailable(skill) && <UpdateAvailableChip size="xs" />}
                </div>
              </td>
              <td className="px-4.5 py-3 text-ink-2">v{skill.version}</td>
              <td className="px-4.5 py-3 text-ink-2">{formatTimestamp(skill.updated_at)}</td>
              <td className="px-4.5 py-3 text-right" onClick={(event) => event.stopPropagation()}>
                <SkillActionsMenu
                  skill={skill}
                  pinned={pinned.has(skill.id)}
                  onOpen={() => navigate(`/skills/${skill.id}`)}
                  onTogglePin={() => onTogglePin(skill.id)}
                  onRemove={() => onRemove(skill)}
                  removing={removingId === skill.id}
                  triggerClassName="rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Inventory, not activity: skills have no runs of their own, so every tile
 *  here is a count of what exists right now and says so in its detail line
 *  rather than implying a measured window it doesn't have. */
function SkillsStatStrip({ skills, loading }: { skills: Skill[]; loading: boolean }) {
  const pending = <Skeleton className="h-[26px] w-10" />;
  const pendingDetail = <Skeleton className="h-3 w-24" />;

  const recentlyAdded = skills.filter(
    (skill) => Date.now() - new Date(skill.created_at).getTime() <= THIRTY_DAYS_MS,
  ).length;
  const inUse = skills.filter((skill) => skill.attached_agents > 0).length;
  const attachments = skills.reduce((total, skill) => total + skill.attached_agents, 0);
  const blocked = skills.filter((skill) => skill.scan_status === 'quarantined').length;
  const fromGit = skills.filter((skill) => skill.source?.kind === 'git').length;
  const updatable = skills.filter(hasUpdateAvailable).length;

  return (
    <StatStrip className="mt-6">
      <StatTile
        label="Skills"
        value={loading ? pending : nf.format(skills.length)}
        detail={loading ? pendingDetail : `${nf.format(recentlyAdded)} added in the last 30 days`}
      />
      <StatTile
        label="In use"
        value={loading ? pending : nf.format(inUse)}
        detail={
          loading
            ? pendingDetail
            : attachments === 0
              ? 'No agent has attached a skill yet'
              : `${nf.format(attachments)} attachment${attachments === 1 ? '' : 's'} across your agents`
        }
      />
      <StatTile
        label="Blocked"
        tone={!loading && blocked > 0 ? 'alert' : undefined}
        value={loading ? pending : nf.format(blocked)}
        detail={
          loading
            ? pendingDetail
            : blocked === 0
              ? 'Nothing blocked — every skill passed'
              : 'Blocked until the content is fixed and re-checked'
        }
      />
      <StatTile
        label="From Git"
        value={loading ? pending : nf.format(fromGit)}
        detail={
          loading
            ? pendingDetail
            : updatable === 0
              ? 'All imported copies match their repository'
              : `${nf.format(updatable)} with a newer version upstream`
        }
      />
    </StatStrip>
  );
}

function SkillCardSkeleton() {
  return (
    <div
      aria-hidden
      className="flex min-h-[128px] flex-col gap-3 rounded border border-hairline bg-surface p-4 shadow-card"
    >
      <div className="flex items-start gap-3">
        <Skeleton className="h-10 w-10 shrink-0 rounded-[10px]" />
        <div className="min-w-0 flex-1 space-y-1.5 pt-0.5">
          <Skeleton className="h-3.5 w-2/3" />
          <Skeleton className="h-3 w-full" />
        </div>
      </div>
      <div className="flex gap-1.5">
        <Skeleton className="h-5 w-20 rounded-full" />
        <Skeleton className="h-5 w-14 rounded-full" />
      </div>
      <div className="mt-auto flex items-center justify-between gap-2">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-3 w-16" />
      </div>
    </div>
  );
}

const LOADING_CARD_COUNT = 6;

export function SkillsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const skills = useQuery({
    queryKey: ['skills'],
    queryFn: listSkills,
    // Stop as soon as nothing is being checked — see the module note.
    refetchInterval: (query) =>
      anyScanPending(query.state.data?.items ?? []) ? SCAN_POLL_MS : false,
  });

  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<SkillFilter>('all');
  const [source, setSource] = useState<SourceFilter>('all');
  const [tab, setTab] = useState<TabKey>('all');
  const [sort, setSort] = useState<SortKey>('name');
  const [view, setView] = useState<ViewMode>(storedView);
  const [confirming, setConfirming] = useState<Skill | null>(null);
  const { pinned, toggle: togglePin, prune: prunePinned } = usePinned('skills');

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['skills'] });

  const create = useMutation({
    mutationFn: () =>
      createSkill({
        content_md: skillScaffold(form.name.trim(), form.description.trim()),
        origin: 'inline',
      }),
    onSuccess: (skill: Skill) => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
      toast(`Created “${skill.name}” — it's being safety-checked now.`, 'success');
      navigate(`/skills/${skill.id}`); // land on the detail page to write it
    },
    onError: () => toast('Could not create this skill.', 'error'),
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteSkill(id),
    onSuccess: () => {
      setConfirming(null);
      invalidate();
      toast('Skill deleted.', 'success');
    },
  });

  const canSave = form.name.trim() !== '';

  const headerAction = useMemo(
    () => (
      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          onClick={() => setImporting(true)}
          icon={<Download className="h-4 w-4" aria-hidden />}
        >
          Import
        </Button>
        <Button
          onClick={() => setAdding((open) => !open)}
          icon={
            adding ? <X className="h-4 w-4" aria-hidden /> : <Plus className="h-4 w-4" aria-hidden />
          }
        >
          {adding ? 'Cancel' : 'New skill'}
        </Button>
      </div>
    ),
    [adding],
  );
  usePageHeader({ title: 'Skills', icon: Sparkles, action: headerAction });

  const allSkills = useMemo(() => skills.data?.items ?? [], [skills.data]);

  useEffect(() => {
    if (skills.data) prunePinned(allSkills.map((skill) => skill.id));
  }, [skills.data, allSkills, prunePinned]);

  const tabCounts = useMemo(
    () => ({
      all: allSkills.length,
      attention: allSkills.filter((skill) => matchesTab(skill, 'attention')).length,
      updated: allSkills.filter((skill) => matchesTab(skill, 'updated')).length,
      unattached: allSkills.filter((skill) => matchesTab(skill, 'unattached')).length,
    }),
    [allSkills],
  );

  function compareSkills(a: Skill, b: Skill): number {
    switch (sort) {
      case 'name':
        return a.name.localeCompare(b.name);
      case 'updated':
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
      case 'attached':
        return b.attached_agents - a.attached_agents;
    }
  }

  function clearFilters() {
    setSearch('');
    setStatus('all');
    setSource('all');
    setTab('all');
  }

  const needle = search.trim().toLowerCase();
  const visibleSkills = useMemo(() => {
    const filtered = allSkills.filter(
      (skill) =>
        matchesSkillSearch(skill, needle) &&
        matchesSkillFilter(skill, status) &&
        matchesSource(skill, source) &&
        matchesTab(skill, tab),
    );
    const pinnedSkills = filtered.filter((skill) => pinned.has(skill.id)).sort(compareSkills);
    const rest = filtered.filter((skill) => !pinned.has(skill.id)).sort(compareSkills);
    return [...pinnedSkills, ...rest];
    // `sort` is in the dep list because `compareSkills` closes over it.
  }, [allSkills, needle, status, source, tab, sort, pinned]);

  const deleteError =
    remove.error instanceof ApiError && remove.error.code === 'skill_attached'
      ? `${remove.error.message}. Open each agent and remove this skill from its Skills section first.`
      : remove.isError
        ? 'Could not delete this skill. Try again.'
        : null;

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Reusable instructions your agents can attach — a SKILL.md document saying what to do and
        when to do it. Write one here, generate one, or import one from a repository.
      </p>

      <Notice
        className="mt-6"
        tone="info"
        icon={ShieldCheck}
        title="Every new or edited skill is safety-checked first"
      >
        Tamtree scans for hidden instructions, leaked passwords and prompt tricks before a skill can
        be attached to an agent — usually under a minute.
      </Notice>

      {adding && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="skill-name">Name</Label>
              <Input
                id="skill-name"
                placeholder="e.g. refund-policy"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="skill-description">When should agents use this?</Label>
              <Input
                id="skill-description"
                placeholder="e.g. When a customer asks for a refund or a return"
                value={form.description}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
              />
            </div>
          </div>
          {create.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || create.isPending}>
              Create skill
            </Button>
          </div>
        </form>
      )}

      {skills.isLoading && (
        <>
          <SkillsStatStrip skills={[]} loading />
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }).map((_, index) => (
              <SkillCardSkeleton key={index} />
            ))}
          </CardGrid>
        </>
      )}
      {skills.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your skills — refresh to try again.
        </p>
      )}

      {skills.data && allSkills.length === 0 && !adding && (
        <EmptyState
          className="mt-6"
          title="No skills yet."
          detail="A skill is a reusable procedure you write once — a refund policy, a house style, a checklist — and attach to any agent that needs it."
          action={
            <div className="mt-4 flex flex-col items-center gap-2">
              <Button variant="soft" onClick={() => setAdding(true)}>
                Create your first skill
              </Button>
            </div>
          }
        />
      )}

      {skills.data && allSkills.length > 0 && (
        <>
          <SkillsStatStrip skills={allSkills} loading={false} />

          <ListToolbar
            className="mt-6"
            search={{
              value: search,
              onChange: setSearch,
              placeholder: 'Search skills…',
              label: 'Search skills',
            }}
            trailing={
              <>
                <ViewToggle
                  value={view}
                  onChange={(value) => {
                    setView(value);
                    persistView(value);
                  }}
                  options={VIEW_OPTIONS}
                  aria-label="Skills view"
                />
                <FilterChip
                  label={`Sort: ${SORT_OPTIONS.find((option) => option.value === sort)?.label}`}
                  options={SORT_OPTIONS}
                  selected={sort}
                  onSelect={(value) => setSort(value as SortKey)}
                />
              </>
            }
          >
            <FilterChip
              label="Status"
              options={SKILL_FILTER_OPTIONS}
              selected={status === 'all' ? undefined : status}
              onSelect={(value) => setStatus(value as SkillFilter)}
            />
            <FilterChip
              label="Source"
              options={SOURCE_OPTIONS}
              selected={source === 'all' ? undefined : source}
              onSelect={(value) => setSource(value as SourceFilter)}
            />
          </ListToolbar>

          <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as TabKey)}>
            <TabsList aria-label="Skill status" variant="underline">
              {TABS.map((entry) => (
                <TabsTrigger key={entry.key} value={entry.key}>
                  {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {visibleSkills.length === 0 ? (
            <EmptyState
              className="mt-6"
              title="No skills match these filters."
              detail="Try a different search, tab, or filter."
              action={
                <Button className="mt-4" variant="soft" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : view === 'cards' ? (
            <CardGrid className="mt-4">
              {visibleSkills.map((skill) => (
                <SkillCard
                  key={skill.id}
                  skill={skill}
                  pinned={pinned.has(skill.id)}
                  onTogglePin={() => togglePin(skill.id)}
                  onRemove={() => setConfirming(skill)}
                  removing={remove.isPending && remove.variables === skill.id}
                />
              ))}
            </CardGrid>
          ) : (
            <SkillsTable
              skills={visibleSkills}
              pinned={pinned}
              onTogglePin={togglePin}
              onRemove={setConfirming}
              removingId={remove.isPending ? remove.variables : undefined}
            />
          )}
        </>
      )}

      <SkillImportDialog isOpen={importing} onClose={() => setImporting(false)} />

      <ConfirmDialog
        isOpen={confirming !== null}
        onClose={() => {
          setConfirming(null);
          remove.reset();
        }}
        onConfirm={() => confirming && remove.mutate(confirming.id)}
        title={confirming ? `Delete “${confirming.name}”?` : 'Delete this skill?'}
        description="Its whole version history goes with it. This can’t be undone."
        confirmLabel="Delete"
        danger
        isConfirming={remove.isPending}
        error={deleteError}
      />
    </div>
  );
}
