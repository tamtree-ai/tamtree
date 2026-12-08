import { Button, Notice } from '../../../components/ui';
import { FSection, Specimen, Stage, StageNote } from '../chrome';

export function CalloutsSection() {
  return (
    <FSection
      id="notes"
      num="11"
      kicker="Callouts & save bar"
      eyebrow="Messages"
      title="A callout says something about the panel it sits in."
      lede="Tone answers “does the reader have to act”, not just “how bad is this”. If it applies to the whole page it is not a callout, it is a banner."
    >
      <Specimen title="Callout" code=".callout" note="Four tones: explains, confirms, degraded, broken.">
        <div className="flex flex-col gap-3">
          <Notice tone="info" title="This agent is a draft">
            Drafts do not answer live traffic. Publish it to route real conversations here.
          </Notice>
          <Notice tone="success" title="Safety check passed">
            No findings. The skill was scanned 4 minutes ago against 218 rules.
          </Notice>
          <Notice tone="warn" title="Two tools run without asking">
            <code className="font-mono text-xs">issue_refund</code> and{' '}
            <code className="font-mono text-xs">send_email</code> have side effects and are set to
            run unattended.
          </Notice>
          <Notice tone="error" title="This skill is quarantined">
            It asked for network access it did not declare. Agents cannot attach it until a
            workspace admin reviews the report.
          </Notice>
        </div>
      </Specimen>

      <Specimen title="Save bar" code=".savebar" note="Appears only when dirty, and says what changed.">
        <Stage tint>
          <div className="flex items-center justify-between gap-4 rounded border border-line bg-nested px-5 py-4">
            <span className="min-w-0 text-sm text-ink-2">
              <b className="font-[620] text-ink">3 unsaved changes</b> — name, instructions, and
              two tools.
            </span>
            <span className="flex shrink-0 items-center gap-2.5">
              <Button variant="ghost" size="sm">
                Discard
              </Button>
              <Button size="sm">Save changes</Button>
            </span>
          </div>
        </Stage>
        <StageNote>
          <strong className="font-[640] text-ink">It always names what changed.</strong> A bare
          “Save” on a twenty-field form leaves the user to remember what they touched, which on
          the third edit of a long page they cannot. This is the only element entitled to
          <code> shadow-bar</code>, and it casts upward because it is floating over content you
          are still reading.
        </StageNote>
      </Specimen>
    </FSection>
  );
}
