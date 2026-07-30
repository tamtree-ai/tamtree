/**
 * /skills/:id — a single skill's SKILL.md, scan status and findings (task
 * 6.2). Read-only: skills have no edit flow today, only create/remove — this
 * mirrors that (view the content in full, remove if you don't want it)
 * rather than inventing an editor nobody asked for. Exists so `EntityCard`'s
 * whole-card-navigates contract has somewhere real to send the click, now
 * that `/skills` is a card grid instead of a table.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router';

import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { Identifier } from '../components/ui/identifier';
import { formatTimestamp } from '../lib/format';
import { deleteSkill, listSkills, type Skill } from '../lib/skills';

function BackLink() {
  return (
    <Link to="/skills" className="text-sm text-brand hover:underline">
      ← Skills
    </Link>
  );
}

export function scanStatusBadge(status: Skill['scan_status']) {
  if (status === 'clean') return <Badge tone="good">Ready</Badge>;
  if (status === 'quarantined') return <Badge tone="critical">Quarantined</Badge>;
  return <Badge tone="neutral">Scanning</Badge>;
}

export function SkillDetailPage() {
  const { id } = useParams<{ id: string }>();
  const skills = useQuery({ queryKey: ['skills'], queryFn: listSkills });
  const skill = skills.data?.items.find((entry) => entry.id === id) ?? null;

  if (skills.isLoading) {
    return (
      <div className="p-8">
        <BackLink />
        <p className="mt-6 text-sm text-ink-3">Loading…</p>
      </div>
    );
  }

  if (!skill) {
    return (
      <div className="p-8">
        <BackLink />
        <p className="mt-6 text-sm text-ink-3">This skill doesn’t exist, or it was removed.</p>
      </div>
    );
  }

  return <SkillDetail skill={skill} />;
}

function SkillDetail({ skill }: { skill: Skill }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const remove = useMutation({
    mutationFn: () => deleteSkill(skill.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['skills'] });
      navigate('/skills');
    },
  });

  return (
    <div className="p-8">
      <BackLink />
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-display text-xl font-semibold text-ink">{skill.name}</h1>
            <Identifier>v{skill.version}</Identifier>
          </div>
          {skill.description && (
            <p className="mt-1 max-w-2xl text-sm text-ink-3">{skill.description}</p>
          )}
          <div className="mt-2 flex items-center gap-2">
            {scanStatusBadge(skill.scan_status)}
            <span className="text-xs text-ink-3">
              Updated {formatTimestamp(skill.updated_at)}
            </span>
          </div>
        </div>
        <Button variant="ghost" disabled={remove.isPending} onClick={() => remove.mutate()}>
          Remove
        </Button>
      </div>

      {skill.scan_status === 'quarantined' && skill.scan_findings.length > 0 && (
        <div className="mt-6 rounded border border-critical-soft bg-critical-soft/30 px-4 py-3 text-[13px] text-critical-ink">
          <p className="font-semibold">Why it&apos;s blocked</p>
          <ul className="mt-1 list-disc pl-5">
            {skill.scan_findings.map((finding, index) => (
              <li key={index}>{finding.detail}</li>
            ))}
          </ul>
        </div>
      )}

      {remove.isError && (
        <p className="mt-4 text-sm text-critical-ink">
          Couldn’t remove that skill — refresh and try again.
        </p>
      )}

      <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
        <div className="border-b border-hairline px-4.5 py-3">
          <h2 className="text-sm font-semibold text-ink">SKILL.md</h2>
        </div>
        <pre className="overflow-x-auto whitespace-pre-wrap px-4.5 py-4 font-mono text-[12.5px] text-ink-2">
          {skill.content_md}
        </pre>
      </div>
    </div>
  );
}
