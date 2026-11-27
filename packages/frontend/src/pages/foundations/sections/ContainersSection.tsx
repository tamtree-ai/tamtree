import { Download, Pencil, Plus, RefreshCw, Star, Trash2 } from 'lucide-react';

import { Button, Card, CardContent, CardFooter, CardHeader, CardTitle, Tooltip } from '../../../components/ui';
import { FSection, Row, Specimen, Stage, StageNote } from '../chrome';

export function ContainersSection() {
  return (
    <FSection
      id="containers"
      num="05"
      kicker="Panel · button"
      eyebrow="Components"
      title="One container. One primary per page."
      lede="Cards, sections, rails and tables are all the same box with different insides — there is no second radius and border to keep in sync."
    >
      <Specimen title="Panel" code=".panel" note="Head, body, foot. The foot sits on the inset surface.">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="min-w-0 flex-1">
                <CardTitle>Model profile</CardTitle>
                <p className="mt-0.5 text-sm text-ink-3">What this agent thinks with.</p>
              </div>
              <Button variant="ghost" size="sm" icon={<Pencil size={15} />}>
                Edit
              </Button>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-[1.55] text-ink-2">
                A panel body is 24px on every side. Nested content sets its own rhythm from the
                4pt steps, never from a second padding scale.
              </p>
            </CardContent>
            <CardFooter>
              <span className="text-xs text-ink-3">Last changed 6 days ago by Sam Rivera</span>
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Without a foot</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-[1.55] text-ink-2">
                The head and foot are both optional. What is not optional is the border: a panel
                with a shadow instead of an edge is the one shape this system does not have.
              </p>
            </CardContent>
          </Card>
        </div>
      </Specimen>

      <Specimen title="Button" code=".btn" note="34px · --r-btn · weight 560. Icon by default.">
        <Stage>
          <Row>
            <Button icon={<Plus size={15} />}>New agent</Button>
            <Button variant="secondary" icon={<Download size={15} />}>
              Import
            </Button>
            <Button variant="ghost" icon={<RefreshCw size={15} />}>
              Re-sync
            </Button>
            <Button variant="danger" icon={<Trash2 size={15} />}>
              Delete
            </Button>
            <Tooltip content="Edit">
              <Button variant="icon" aria-label="Edit">
                <Pencil size={16} />
              </Button>
            </Tooltip>
            <Button variant="accent" size="sm" icon={<Plus size={14} />}>
              Add step
            </Button>
          </Row>
          <Row className="mt-5 border-t border-line pt-5">
            <Button size="sm" icon={<Plus size={14} />}>
              Small
            </Button>
            <Button size="sm" variant="secondary">
              Cancel
            </Button>
            <Button size="lg" icon={<Plus size={16} />}>
              Large
            </Button>
            <Button loading>Saving</Button>
            <Button disabled icon={<Plus size={15} />}>
              Disabled
            </Button>
          </Row>
        </Stage>
        <StageNote>
          <strong className="font-[640] text-ink">Cancel has no icon, and that is the rule
          working.</strong> Rule 06 says buttons carry an icon because it makes a toolbar
          scannable without reading it — and because a glyph survives a label translated into a
          language that runs 40% longer. Dismissals are the exception: there is no icon for “no”
          that is clearer than the word.
          <br />
          <br />
          <strong className="font-[640] text-ink">Accent is not a fourth emphasis level.</strong>{' '}
          It's the canvas's floating Add-step chip — full radius and a brand fill so it reads as
          the one actionable thing in a cluster of neutral icon buttons, never placed beside a
          primary where it would compete for the same attention.
        </StageNote>
      </Specimen>

      <Specimen
        title="Tooltip"
        code=".tooltip"
        note="A label for a glyph, or a note for a word. Never for anything you must read."
      >
        <Stage>
          <Row>
            <Tooltip content="Re-sync from source">
              <Button variant="icon" size="sm" aria-label="Re-sync from source" icon={<RefreshCw size={15} aria-hidden />} />
            </Tooltip>
            <Tooltip content="Export as JSON">
              <Button variant="icon" size="sm" aria-label="Export as JSON" icon={<Download size={15} aria-hidden />} />
            </Tooltip>
            <Tooltip content="Add to favourites">
              <Button variant="icon" size="sm" aria-label="Add to favourites" icon={<Star size={15} aria-hidden />} />
            </Tooltip>
            <Tooltip content="Delete permanently">
              <Button
                variant="icon"
                size="sm"
                aria-label="Delete permanently"
                icon={<Trash2 size={15} aria-hidden />}
                className="text-danger-ink hover:bg-danger-soft hover:text-danger-ink"
              />
            </Tooltip>
            <span className="ml-2 text-sm text-ink-3">Hover, or tab to one.</span>
          </Row>
          <Row className="mt-5 border-t border-line pt-5">
            <span className="text-sm text-ink-2">
              A run is{' '}
              <Tooltip
                variant="note"
                content="One execution of one workflow, from trigger to terminal state. Distinct from a step, which is one node inside it."
              >
                <span tabIndex={0} className="underline decoration-dotted underline-offset-4">
                  side-effecting
                </span>
              </Tooltip>{' '}
              when it can change something outside Tamtree.
            </span>
          </Row>
        </Stage>
        <StageNote>
          <strong className="font-[640] text-ink">An icon-only control without one is
          unfinished.</strong> A glyph is a guess until someone confirms it, and the confirmation
          has to be reachable by hover <em>and</em> by keyboard focus — which is why the trigger is
          the control itself, never a wrapper around it. The label stays on the button as{' '}
          <code className="font-mono text-xs">aria-label</code> as well: a tooltip that never opens
          must still leave the button with a name.
          <br />
          <br />
          <strong className="font-[640] text-ink">Two registers, and the wide one is the rare
          one.</strong> <code className="font-mono text-xs">label</code> sizes to a word or two and
          is what an icon button takes. <code className="font-mono text-xs">note</code> is 262px and
          wraps, for explaining a term the first time it appears. Nothing a person must read to
          finish a task belongs in either — a tooltip is unreachable on touch and gone the moment
          the pointer moves.
        </StageNote>
      </Specimen>
    </FSection>
  );
}
