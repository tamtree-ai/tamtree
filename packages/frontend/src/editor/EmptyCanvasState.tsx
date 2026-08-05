/**
 * A canvas with nothing on it.
 *
 * Rarer than it sounds: a new workflow arrives with a trigger already placed
 * (`pipelineStarterDefinition`), so this is reached by deleting the last step,
 * or by opening a flow that came from the API, the CLI or an import with an
 * empty definition. Both are real, and both used to land you on an infinite
 * expanse of dots with no indication that the rail above was where to look.
 *
 * ## No templates yet, on purpose
 *
 * The plan called for a 2×2 of template cards here. The templates themselves
 * are a product decision that has not been made, and inventing four plausible
 * ones would mean shipping content nobody signed off, then unpicking it. The
 * frame ships; the grid slots straight in under the heading when there are real
 * definitions to put in it, with no redesign.
 *
 * ## Pipeline only
 *
 * A crew editor keeps its sidebar palette, which carries its own "Build your
 * crew" empty state — two competing empty states on one screen is worse than
 * either.
 */

export interface EmptyCanvasStateProps {
  /** Opens the step picker — the same one every other add route opens. */
  onAddStep: () => void;
}

export function EmptyCanvasState({ onAddStep }: EmptyCanvasStateProps) {
  return (
    /* Above the dot grid, below every dialog. `pointer-events-none` on the
       backdrop so the canvas underneath still pans and zooms — this is a
       prompt, not a modal, and trapping the pointer would make an empty canvas
       feel broken rather than empty. */
    <div className="pointer-events-none absolute inset-0 z-[5] flex items-center justify-center p-6">
      <div className="pointer-events-auto flex max-w-[420px] flex-col items-center gap-3 rounded-[18px] border-2 border-dashed border-hairline-2 bg-surface/80 px-8 py-9 text-center shadow-card backdrop-blur">
        <h2 className="font-display text-[19px] font-bold text-ink">What are you trying to build?</h2>
        <p className="text-[13px] leading-[1.5] text-ink-2">
          A workflow is a sequence of steps. Most start with a trigger — something that says when to
          run — and go from there.
        </p>
        <button
          type="button"
          onClick={onAddStep}
          className="mt-1 rounded-[10px] bg-brand px-4 py-2 text-[13px] font-semibold text-white shadow-card transition-colors duration-micro ease-standard hover:bg-brand-hover"
        >
          Add the first step
        </button>
        <p className="text-[11.5px] text-ink-3">
          or press{' '}
          <kbd className="rounded-[4px] border border-hairline-2 bg-surface px-[5px] font-sans text-[11px]">
            ⌘K
          </kbd>{' '}
          for anything else
        </p>
      </div>
    </div>
  );
}
