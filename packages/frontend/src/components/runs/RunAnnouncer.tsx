/**
 * §8.3 — the `aria-live` region for a run in flight, and the rule about when it
 * is allowed to speak.
 *
 * **It says nothing about the state you arrived in.** A live region rendered
 * with its text already in it is announced on load by several screen readers,
 * so opening a finished run would greet the reader with *"Done. 5 steps
 * finished."* — a fact the hero, the badge and the stat strip are all already
 * carrying, read aloud as though something had just happened. So the first
 * sentence is remembered and not spoken; the region reports **changes**, which
 * is the only thing it can tell a reader that the page cannot.
 *
 * After the first change it stays live: a run that goes running → waiting →
 * running is announcing something real each time, including when it arrives
 * back at a sentence it has said before.
 *
 * **`ready` is what makes "the state you arrived in" mean anything**, and the
 * browser is what proved it necessary. The page renders as soon as the *run*
 * row arrives, and its steps and its trace land afterwards — so the first
 * sentence is "Done." over an empty step list, the second is "Done. 4 steps
 * finished." over a loaded one, and the second is a change. Opening a run that
 * finished last Tuesday announced it. The baseline has to be taken once the
 * facts behind the sentence are in, not on the first frame that can compose
 * one: until `ready`, nothing is remembered and nothing is said.
 *
 * `polite`, not `assertive`, including for the approval gate. `assertive`
 * interrupts whatever is being read — and what is being read on this page is
 * very often the run itself. The gate parks the run for as long as it takes;
 * the next pause in the reading is soon enough, and `ApprovalBanner` is on
 * screen either way.
 */

import { useEffect, useRef, useState } from 'react';

export interface RunAnnouncerProps {
  /** The sentence for the run's current state — `runAnnouncement()`. */
  sentence: string;
  /**
   * Whether every query the sentence is composed from has answered. A sentence
   * built from half-loaded facts is not the state the reader arrived in — it is
   * the page still arriving — and taking it as the baseline turns the rest of
   * the loading into news. See the note above.
   */
  ready?: boolean;
}

export function RunAnnouncer({ sentence, ready = true }: RunAnnouncerProps) {
  const arrival = useRef<string | null>(null);
  /* Once it has spoken it keeps speaking, even if the run comes back round to
     the sentence it arrived on. Without this the region would fall silent for
     exactly the state the reader has already been told about once — which is
     not the same thing as the state they arrived in. */
  const spoken = useRef(false);
  const [live, setLive] = useState('');

  useEffect(() => {
    if (!ready) return;
    if (arrival.current === null) arrival.current = sentence;
    if (!spoken.current && sentence === arrival.current) return;
    spoken.current = true;
    setLive(sentence);
  }, [sentence, ready]);

  return (
    <p aria-live="polite" className="sr-only" data-testid="run-announcer">
      {live}
    </p>
  );
}
