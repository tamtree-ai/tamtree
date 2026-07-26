/**
 * /skills — WS3 reusable prompt modules (P4.8): SKILL.md documents scanned
 * before agents can attach them. Add a skill in markdown, see scan status in
 * the table, remove ones you no longer need.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Label } from '../components/ui/label';
import { formatTimestamp } from '../lib/format';
import { createSkill, deleteSkill, listSkills, type Skill } from '../lib/skills';
import { cn } from '../lib/utils';

const SKILL_SCAFFOLD = `---
name: my-skill
description: What this skill teaches the agent.
---

Write the instructions for the agent here.`;

const EMPTY_FORM = { contentMd: '' };

function scanStatusBadge(status: Skill['scan_status']) {
  if (status === 'clean') {
    return (
      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
        Ready
      </span>
    );
  }
  if (status === 'quarantined') {
    return (
      <span className="rounded-full bg-critical-soft px-2 py-0.5 text-[12px] font-semibold text-critical-ink">
        Quarantined
      </span>
    );
  }
  return (
    <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
      Scanning
    </span>
  );
}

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
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Version</th>
                <th className="px-4.5 py-2.5 font-semibold">Updated</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {skills.data.items.map((skill: Skill) => (
                <tr key={skill.id} className="border-b border-hairline last:border-b-0">
                  <td className="px-4.5 py-3 font-medium text-ink">
                    <div>{skill.name}</div>
                    {skill.scan_status === 'quarantined' &&
                      skill.scan_findings.map((finding, index) => (
                        <p key={index} className="mt-1 text-xs text-critical-ink/80">
                          Why it&apos;s blocked: {finding.detail}
                        </p>
                      ))}
                  </td>
                  <td className="px-4.5 py-3">{scanStatusBadge(skill.scan_status)}</td>
                  <td className="px-4.5 py-3 text-ink-2">v{skill.version}</td>
                  <td className="px-4.5 py-3 text-ink-2">
                    {formatTimestamp(skill.updated_at)}
                  </td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(skill.id)}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
