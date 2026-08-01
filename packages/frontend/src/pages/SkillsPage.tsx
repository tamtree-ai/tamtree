/**
 * /skills — WS3 reusable prompt modules (P4.8): SKILL.md documents scanned
 * before agents can attach them. Add a skill in markdown, see scan status in
 * the table, remove ones you no longer need.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { CountChip } from '../components/ui/count-chip';
import { EntityCard } from '../components/ui/entity-card';
import { Identifier } from '../components/ui/identifier';
import { Label } from '../components/ui/label';
import { formatTimestamp } from '../lib/format';
import { createSkill, deleteSkill, listSkills, type Skill } from '../lib/skills';
import { cn } from '../lib/utils';
import { scanStatusBadge } from './SkillDetailPage';

const SKILL_SCAFFOLD = `---
name: my-skill
description: What this skill teaches the agent.
---

Write the instructions for the agent here.`;

const EMPTY_FORM = { contentMd: '' };

export function SkillsPage() {
  const queryClient = useQueryClient();
  const skills = useQuery({ queryKey: ['skills'], queryFn: listSkills });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['skills'] });

  const create = useMutation({
    mutationFn: () => createSkill({ content_md: form.contentMd.trim() }),
    onSuccess: () => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteSkill(id),
    onSuccess: invalidate,
  });

  const canSave = form.contentMd.trim() !== '';

  const openAddForm = () => {
    setForm({ contentMd: SKILL_SCAFFOLD });
    setAdding(true);
  };

  const toggleAdding = () => {
    if (adding) {
      setForm(EMPTY_FORM);
      setAdding(false);
      return;
    }
    openAddForm();
  };

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Skills</h1>
          <p className="mt-1 text-sm text-ink-3">
            Reusable prompt modules your agents can attach — written as SKILL.md, scanned before
            they can be used.
          </p>
        </div>
        <Button onClick={toggleAdding}>{adding ? 'Cancel' : 'Add skill'}</Button>
      </div>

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
              <Label htmlFor="skill-content">SKILL.md</Label>
              <textarea
                id="skill-content"
                rows={10}
                placeholder="Write your skill as a SKILL.md document…"
                value={form.contentMd}
                onChange={(event) => setForm({ contentMd: event.target.value })}
                className={cn(
                  'font-mono w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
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
              Save skill
            </Button>
          </div>
        </form>
      )}

      {skills.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {skills.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your skills — refresh to try again.
        </p>
      )}

      {skills.data && skills.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No skills yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add a skill to teach your agents reusable procedures.
          </p>
          <Button className="mt-4" variant="soft" onClick={openAddForm}>
            Add your first skill
          </Button>
        </div>
      )}

      {skills.data && skills.data.items.length > 0 && (
        <CardGrid className="mt-6">
          {skills.data.items.map((skill: Skill) => {
            const blocked =
              skill.scan_status === 'quarantined' && skill.scan_findings.length > 0
                ? `Why it's blocked: ${skill.scan_findings.map((finding) => finding.detail).join(' ')}`
                : (skill.description || undefined);
            return (
              <EntityCard
                key={skill.id}
                to={`/skills/${skill.id}`}
                title={skill.name}
                badge={<Identifier>v{skill.version}</Identifier>}
                description={blocked}
                chips={
                  <>
                    {scanStatusBadge(skill.scan_status)}
                    {skill.scan_status === 'quarantined' && skill.scan_findings.length > 0 && (
                      <CountChip
                        count={skill.scan_findings.length}
                        label={skill.scan_findings.length === 1 ? 'finding' : 'findings'}
                        tone="warning"
                      />
                    )}
                  </>
                }
                footer={<span>Updated {formatTimestamp(skill.updated_at)}</span>}
                actions={
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={remove.isPending}
                    onClick={() => remove.mutate(skill.id)}
                  >
                    Remove
                  </Button>
                }
              />
            );
          })}
        </CardGrid>
      )}
    </div>
  );
}
