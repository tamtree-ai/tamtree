/**
 * "+ New skill" (T11, D-SK1) — start from a blank page, or describe what you
 * want and let a model write the first draft.
 *
 * **IS5 is the load-bearing rule here: a draft does not exist.**
 * `/api/skills/generate` writes nothing, and neither does this dialog until the
 * user presses Save — at which point the draft takes the ordinary create path
 * and is parsed, scanned and quarantined-if-needed exactly like something typed
 * by hand (IS3). Generated content is not privileged content, and "Save &
 * re-check" says so on the button.
 *
 * The draft opens in the formatted editor rather than raw markdown, which is
 * only honest because the generator's system prompt asks for unwrapped
 * paragraphs — soft-wrapped prose does not survive the WYSIWYG serializer, and
 * `InstructionsEditor` opens raw when it would not (IS8). So this dialog does
 * *not* force a mode: it mounts the editor on the generated text and lets that
 * guard make the call. A generation that comes back hand-wrapped opens as
 * markdown with the editor's own explanation, instead of silently reformatting a
 * document on first sight.
 *
 * `origin` is `generated` for the AI path and `inline` for the blank one — the
 * provenance badge on the list is the user's record of which is which.
 */

import { useMutation, useQuery } from '@tanstack/react-query';
import { FileText, Sparkles } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { SkillRefinePanel } from './SkillRefinePanel';
import { listModelProfilesByModality } from '../../lib/models';
import { createSkill, generateSkill, type Skill } from '../../lib/skills';
import {
  NAME_MAX_LENGTH,
  parseSkillMarkdown,
  skillContentToSave,
  skillScaffold,
  type ParsedSkill,
} from '../../lib/skillmd';
import { InstructionsEditor } from '../editor/InstructionsEditor';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Modal } from '../ui/modal';
import { Notice } from '../ui/notice';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../ui/select';

type Step = 'choose' | 'blank' | 'describe' | 'draft';

/** The Select value standing for "whatever the workspace already defaults to". */
const WORKSPACE_DEFAULT = '__default__';

const BODY_PLACEHOLDER =
  'Write the procedure the agent should follow — the steps, the rules, the examples.';

function errorMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Something went wrong.';
}

/** The generated document, split for the form — falling back to "it is all
 *  body" if the strict parser refuses it, so the text is always reachable. */
function parseOrFallback(markdown: string): ParsedSkill {
  try {
    return parseSkillMarkdown(markdown);
  } catch {
    return { name: '', description: '', body: markdown };
  }
}

export function NewSkillDialog({
  isOpen,
  onClose,
  onCreated,
}: {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (skill: Skill) => void;
}) {
  const [step, setStep] = useState<Step>('choose');
  const [form, setForm] = useState({ name: '', description: '' });
  const [prompt, setPrompt] = useState('');
  const [profile, setProfile] = useState(WORKSPACE_DEFAULT);

  /** What the generator returned, byte for byte. Kept beside the draft so an
   *  untouched draft saves exactly what the model wrote (the IS8 rule, reused
   *  here for a document that has no stored version yet). */
  const [generated, setGenerated] = useState('');
  const [draft, setDraft] = useState<ParsedSkill>({ name: '', description: '', body: '' });
  /** Bumped per generation so the editor re-makes its raw/WYSIWYG judgement on
   *  a genuinely new document rather than inheriting the last one's mode. */
  const [nonce, setNonce] = useState(0);
  const [refining, setRefining] = useState(false);

  const models = useQuery({
    queryKey: ['model-profiles', 'chat'],
    queryFn: () => listModelProfilesByModality('chat'),
    enabled: isOpen && step === 'describe',
  });

  const generate = useMutation({
    mutationFn: () =>
      generateSkill({
        prompt: prompt.trim(),
        ...(profile === WORKSPACE_DEFAULT ? {} : { model_profile: profile }),
      }),
    onSuccess: (result) => {
      setGenerated(result.skill_markdown);
      setDraft(parseOrFallback(result.skill_markdown));
      setNonce((value) => value + 1);
      setStep('draft');
    },
  });

  const createBlank = useMutation({
    mutationFn: () =>
      createSkill({
        content_md: skillScaffold(form.name.trim(), form.description.trim()),
        origin: 'inline',
      }),
    onSuccess: (skill) => finish(skill),
  });

  const saveDraft = useMutation({
    mutationFn: () =>
      createSkill({ content_md: skillContentToSave(generated, draft), origin: 'generated' }),
    onSuccess: (skill) => finish(skill),
  });

  function reset() {
    setStep('choose');
    setForm({ name: '', description: '' });
    setPrompt('');
    setProfile(WORKSPACE_DEFAULT);
    setGenerated('');
    setDraft({ name: '', description: '', body: '' });
    setRefining(false);
    generate.reset();
    createBlank.reset();
    saveDraft.reset();
  }

  function finish(skill: Skill) {
    reset();
    onCreated(skill);
  }

  function close() {
    reset();
    onClose();
  }

  const set = <K extends keyof ParsedSkill>(key: K, value: ParsedSkill[K]) =>
    setDraft((current) => ({ ...current, [key]: value }));

  /** What Save would send right now — also what a refine turn revises. */
  const draftMarkdown = skillContentToSave(generated, draft);

  const applyRefinement = (markdown: string) => {
    setGenerated(markdown);
    setDraft(parseOrFallback(markdown));
  };

  return (
    <>
      <Modal
        isOpen={isOpen}
        onClose={close}
        maxWidth={step === 'draft' ? 880 : 560}
        title={
          step === 'draft'
            ? 'Review your draft'
            : step === 'describe'
              ? 'Describe the skill'
              : step === 'blank'
                ? 'New skill'
                : 'Start a new skill'
        }
        description={
          step === 'choose'
            ? 'A skill is a reusable procedure — write it yourself, or describe it and edit what comes back.'
            : undefined
        }
        footer={footerFor()}
      >
        {step === 'choose' && (
          <div className="grid gap-3 sm:grid-cols-2">
            <StartOption
              icon={<FileText size={18} aria-hidden />}
              title="Blank page"
              detail="Name it, say when to use it, and write the instructions yourself."
              onClick={() => setStep('blank')}
            />
            <StartOption
              icon={<Sparkles size={18} aria-hidden />}
              title="Describe it"
              detail="A line or two about what it should teach, and a model writes the first draft."
              onClick={() => setStep('describe')}
            />
          </div>
        )}

        {step === 'blank' && (
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="skill-name">Name</Label>
              <Input
                id="skill-name"
                maxLength={NAME_MAX_LENGTH}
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
            {createBlank.isError && (
              <p className="text-sm text-critical-ink">{errorMessage(createBlank.error)}</p>
            )}
          </div>
        )}

        {step === 'describe' && (
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="skill-prompt">What should this skill teach your agents?</Label>
              <textarea
                id="skill-prompt"
                rows={5}
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                placeholder="A line or two — e.g. “How to answer a refund request for our EU store, including the 14-day window and what to do when it has passed.”"
                className="w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] leading-relaxed text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="skill-model">Model</Label>
              <Select value={profile} onValueChange={setProfile}>
                <SelectTrigger id="skill-model" aria-label="Model for the draft">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={WORKSPACE_DEFAULT}>Workspace default</SelectItem>
                  {(models.data?.items ?? []).map((model) => (
                    <SelectItem key={model.id} value={model.name}>
                      {model.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            {generate.isPending && (
              <p className="text-[13px] text-ink-3">The generator is writing your skill…</p>
            )}
            {generate.isError && (
              <Notice
                tone="error"
                title="The draft didn’t come back"
                actions={
                  <Button size="sm" variant="ghost" onClick={() => generate.mutate()}>
                    Retry
                  </Button>
                }
              >
                {errorMessage(generate.error)}
              </Notice>
            )}
          </div>
        )}

        {step === 'draft' && (
          <div className="flex flex-col gap-4">
            <Notice tone="warning" title="AI-generated draft — review it, then save">
              Nothing has been created yet. Read it, change anything you like, then “Save &
              re-check” to create the skill and run the safety check.
            </Notice>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="draft-name">Name</Label>
              <Input
                id="draft-name"
                maxLength={NAME_MAX_LENGTH}
                value={draft.name}
                onChange={(event) => set('name', event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="draft-description">When should agents use this?</Label>
              <Input
                id="draft-description"
                value={draft.description}
                onChange={(event) => set('description', event.target.value)}
              />
            </div>
            <InstructionsEditor
              key={nonce}
              label="Instructions"
              placeholder={BODY_PLACEHOLDER}
              minRows={12}
              value={draft.body}
              onChange={(markdown) => set('body', markdown)}
            />
            {saveDraft.isError && (
              <p className="text-sm text-critical-ink">{errorMessage(saveDraft.error)}</p>
            )}
          </div>
        )}
      </Modal>

      <SkillRefinePanel
        isOpen={refining}
        onClose={() => setRefining(false)}
        currentMarkdown={draftMarkdown}
        onApply={applyRefinement}
        resetKey={`draft-${nonce}`}
        skillName={draft.name || undefined}
      />
    </>
  );

  function footerFor() {
    if (step === 'choose') {
      return (
        <Button variant="ghost" onClick={close}>
          Cancel
        </Button>
      );
    }
    if (step === 'blank') {
      return (
        <>
          <Button variant="ghost" onClick={() => setStep('choose')}>
            Back
          </Button>
          <Button
            disabled={form.name.trim() === ''}
            loading={createBlank.isPending}
            onClick={() => createBlank.mutate()}
          >
            Create skill
          </Button>
        </>
      );
    }
    if (step === 'describe') {
      return (
        <>
          <Button variant="ghost" onClick={() => setStep('choose')}>
            Back
          </Button>
          <Button
            disabled={prompt.trim() === ''}
            loading={generate.isPending}
            onClick={() => generate.mutate()}
          >
            Generate
          </Button>
        </>
      );
    }
    return (
      <>
        <Button variant="ghost" onClick={() => setStep('describe')}>
          Start over
        </Button>
        <Button variant="ghost" onClick={() => setRefining(true)}>
          Refine with AI
        </Button>
        <Button
          disabled={draft.name.trim() === ''}
          loading={saveDraft.isPending}
          onClick={() => saveDraft.mutate()}
        >
          Save &amp; re-check
        </Button>
      </>
    );
  }
}

function StartOption({
  icon,
  title,
  detail,
  onClick,
}: {
  icon: ReactNode;
  title: string;
  detail: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex flex-col gap-1.5 rounded-[12px] border border-hairline-2 bg-surface p-4 text-left transition-colors hover:border-brand hover:bg-hover"
    >
      <span className="flex items-center gap-2 text-[14px] font-bold text-ink">
        <span className="text-brand">{icon}</span>
        {title}
      </span>
      <span className="text-[12.5px] leading-relaxed text-ink-3">{detail}</span>
    </button>
  );
}
