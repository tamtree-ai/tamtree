/**
 * What one upstream step looks like to everything that offers its data.
 *
 * This type lived in `InsertDataMenu.tsx` because that menu was the first thing
 * to need it, and eight modules ended up importing a *type* from a component
 * they never render. It moved here when that menu was retired in favour of
 * `insertpicker/` — the type outlived the component, which is the usual sign it
 * was never the component's to own.
 */

import type { NodeManifest } from './types';

export interface UpstreamRef {
  id: string;
  name: string;
  /** Which of the step's outputs this row offers — an If's `true`, a Switch's
   *  `"0"`. Absent means `main`, so a step that declares only `main` (every
   *  ordinary one) yields exactly the single row it always did. A step with
   *  several outputs contributes one `UpstreamRef` per port, all sharing `id`
   *  — the pair `(id, port)` is what identifies a row, never `id` alone. */
  port?: string;
  /** True when this step is a trigger node — only used for the empty-state
   *  wording, which is the one place the difference is worth saying. */
  isTrigger?: boolean;
  /** The fields a step tile is drawn from (`tileFor`, `editor/tiles.ts`) plus
   *  the kind pill's label. Optional: a step this session has never fetched a
   *  manifest for still has to render a row rather than vanish, so its absence
   *  falls back the same way `tileFor` does for an unshipped category — empty
   *  category, `action` kind. */
  manifest?: Pick<NodeManifest, 'category' | 'kind' | 'display_name'>;
}
