# topic-to-video — two ways to run N steps

Give it a topic. Get back five scene images in your Asset Library and a
slideshow video made from them.

The job is an excuse. This package exists to show the **same work built twice**,
because Tamtree has two ways to do something N times and the difference between
them is the thing authors most often get wrong:

| | Flow 1 — *the simple way* | Flow 2 — *the resilient way* |
|---|---|---|
| Flow | `topic-to-video` | `topic-to-video-loop` (+ body `generate-one-scene`) |
| How it repeats | The item list **is** the loop: `Split Out` makes five items and each later step runs five times inside **one** step | An explicit **Loop** node runs a published body flow **once per scene** |
| Authoring cost | Nothing. It is what happens by default | A second flow, published first |
| One scene fails | The whole step fails; all five are lost | That scene lands on the loop's `failed` output; the other four ship |
| Retry | Re-runs **all five** — you pay for the images that already worked | Re-runs **one** |
| Step budget | One `timeout_s` covers all five calls | Each pass gets its own |
| Progress | One step, in flight until it is done | One pass per scene in the run timeline |

Neither is the "advanced" one. **Start with flow 1** — for five fast images it
is correct and simpler. Move to flow 2 when the symptoms below show up.

Everything runs on **shipped nodes**. There is no plugin here and no
vendor-specific node type: fal.ai appears only in a URL and a request body,
both of which are flow data, so pointing these flows at Replicate, OpenAI
Images or Stability is editing two params. (Earlier versions of this package
shipped a `falai.generate_image` plugin. It became unnecessary when the HTTP
Request node learned to send a saved API key — see "What made this possible".)

Planning history and the gaps this example ran into live in the planning repo,
`changes/2026-08-04-topic-to-image-workflow/`.

## What's inside

```
topic-to-video/
└── template/                             # declarative package — no code tier
    ├── template.yaml                     # the fal_ai credential slot + 3 flows
    └── flows/
        ├── topic-to-video.yaml           # flow 1 — the simple way
        ├── topic-to-video-loop.yaml      # flow 2 — the resilient way (parent)
        └── generate-one-scene.yaml       # flow 2's loop body
```

No `plugin/` directory and no wheel to build: the whole package installs at
runtime, with no restart and no operator. It works on a hosted, multi-tenant install up to the
video step — see "Known gaps".

## Reading the two flows

Both flows start the same way:

1. **Manual Trigger** — run with `{"topic": "the water cycle"}`.
2. **Extract** — one model call turns the topic into exactly five scenes, each
   with a `title` and a `visual_prompt` written for a text-to-image model.
   `model_profile` is blank, so it uses the workspace's default chat model.
3. **Split Out** — the one `scenes` array becomes five items. This is the
   fan-out, and it needs no loop node.

Then they diverge for exactly two steps, and converge again:

**Flow 1** calls the vendor inline:

```
split_scenes → http_request POST → http_request GET (binary) → save_image → …
```

Both HTTP steps run their own `for item in items` loop over the five scenes.
One step, five calls, one budget, one retry scope, one failure.

**Flow 2** puts those same two steps inside a body flow and loops it:

```
split_scenes → per_scene (Loop, batch_size 1) → save_image → …

  body `generate-one-scene`:
    subworkflow_trigger → http_request POST → http_request GET (binary) → label_image
```

`batch_size: 1` means one pass is one scene. `on_item_error: skip` sends a
failed scene to the loop's `failed` output and carries on.

From `save_image` onward the two flows are **identical** — deliberately, and a
test enforces it. The only edit is the transformation itself, which is what the
editor's **"Move into a loop"** action does for you — body flow, publish,
rewiring and all ([the ramp](https://docs.tamtree.io/user-guide/workflows/pipelines-and-crews/#from-one-to-the-other)).

Try it on flow 1 and it teaches the second detail below on its own. Selecting
`generate_image → fetch_image → save_image` is **refused**, naming the reason:
`save_image` reads `$node('split_scenes')`, which stays outside the loop. The
action will not silently move an expression it would break — and the fix is
exactly what flow 2 does, carry the title inside the pass (`label_image`), so
nothing has to reach back across the boundary at all.

Two details in flow 2 worth copying:

- **The body hands the image back directly.** A pass's output items are copied
  to the parent whole, attachments included, so the bytes cross the loop
  boundary with no Asset Library round-trip needed to get them there.
- **The body puts the scene title back on the item** (`label_image`, a Set
  Fields step). The HTTP node emits `{status, headers, body}` and drops its
  input's fields, so flow 1 has to reach back by position:
  `{{ $node('split_scenes').items[$item].json['title'] }}`. That recipe is
  correct in flow 1, where every step emits one output per input in order — and
  **wrong in flow 2**, because `on_item_error: skip` can drop a scene and shift
  every later index. Reading the title inside the pass avoids the whole
  question: with one item per pass there is no index to get wrong.

## When to move from flow 1 to flow 2

Three symptoms, in the order you tend to hit them:

1. **All-or-nothing failure.** One flaky vendor call fails the step and you
   lose the four images you already paid for. `on_error` is per *node*, not per
   item; the Loop's `on_item_error: skip` is the only per-item error tolerance
   in the system.
2. **Retries that re-pay.** Turning on `retry_on_fail` in flow 1 re-runs the
   step, which re-runs *all* the items. In flow 2 a retry re-runs one pass.
3. **A step that takes too long.** Flow 1's one step needs a budget covering
   every call: five images at ~4 s is ~20 s, but twenty images at ~10 s is over
   three minutes in a single step. Flow 2's budget is per scene, so it does not
   grow with N.

On budgets specifically — worth knowing if you read older notes on this: a node
step used to be killed at ~30 s by its own heartbeat timeout regardless of what
`timeout_s` said, which made the in-node loop a much worse deal than it looked.
That was measured, confirmed, and fixed while this package was being rebuilt
(the engine now heartbeats in the background while a step runs), so **the
`timeout_s` you set is now the budget you actually get**. Both flows here set it
explicitly rather than relying on the 120 s default. The case for the Loop node
is now the other three: per-item failure isolation, per-pass retries, and
visible progress.

Rules of thumb: **five fast images → flow 1.** **Slow models, or N past ~10, or
scenes you cannot afford to regenerate → flow 2.**

Note that **neither flow runs anything in parallel**. A pipeline run is
sequential throughout — nodes, loop passes, and items within a step. N images
cost N × latency either way; the choice is about failure and budget, not speed.

## What made this possible

Two generic capabilities, both landed for this rebuild, neither vendor-specific:

- **The HTTP Request node can send a saved API key** (`auth: credential` plus a
  credential slot). This is what deleted the plugin: any vendor image API is now
  reachable from the shipped palette. A key typed into the `headers` param
  instead would fail the package secret scan at both export and import — and
  expressions deliberately have no credential namespace, since params are
  persisted per run step and a secret reachable from `{{ }}` would land in run
  history.
- **The Media node's `slideshow` preset** turns stills into a video. `concat`
  only joins existing clips; five stills through it yield five frames.

## Setup

**Prerequisites**

- A [fal.ai](https://fal.ai) account and API key (or any image API — adjust the
  URL and body).
- A workspace model profile configured for chat (used by the Extract step).
- For the video steps only: a self-hosted instance with `ffmpeg` on the
  worker's `PATH` (or `TAMTREE_FFMPEG_BIN` set). The Media node is refused on
  hosted/multi-tenant deployments (SEC-D3). Everything up to and including
  saving the five images runs anywhere, Cloud included.

**1. Import the package** (no restart, no pip):

```bash
tamtree template install examples/packages/topic-to-video/template --workspace <workspace-id>
```

At import, bind the `fal_ai` credential slot to an **API key** credential
holding your fal.ai key. Store it as fal.ai wants to receive it — the generic
API-key credential's value *is* the header value, so for fal.ai that is
`Key <your-token>`, not the bare token.

**2. Publish the loop body before running flow 2.** Installed flows arrive as
drafts (§17.9), and a Loop resolves its body's *published* version when the run
is planned. Open **Generate one scene** and publish it first; the parent then
runs. Skipping this gives you `loop node 'per_scene' references flow …, which
has no published version` — the error is accurate, and this is why it happens.
Flow 1 has no body flow and needs no publish step.

**3. Run it** with `{"topic": "the water cycle"}` — from the editor's Run panel,
or from a shell:

```bash
tamtree run topic-to-video --input '{"topic": "the water cycle"}'
```

Try flow 1 first, then flow 2, and compare the run timelines: one step versus
five passes.

The `--input` is not optional here. Without it the Manual Trigger emits one
empty item, `{{ $json['topic'] }}` resolves to nothing, and the Extract step
cheerfully invents scenes about nothing in particular — a run that succeeds and
bills you for five images of the wrong thing.

**Cost and latency.** This package is **not** hermetic — every run makes five
real image-generation calls and costs real money. Five images plus the
slideshow render typically finishes in under a minute. There is no bundled
fixture standing in for the vendor; keep that in mind before wiring either flow
to a schedule trigger.

## Known gaps

The full list, with more context, is in the planning repo at
`changes/2026-08-04-topic-to-image-workflow/gaps.md`. The short version, as it
stands after this rebuild:

- **Resolved here — no stills→video preset.** The `slideshow` preset now ships
  in core (`packages/nodes`). The deeper gap behind it stands: **curated tool
  backends are not plugin-extensible** — only code inside `packages/nodes` can
  register a `CuratedBackend`/`Preset`, so a third party cannot add its own
  ffmpeg preset from a package.
- **Resolved here — no credential on the HTTP node.** `auth: credential` closes
  it. The remaining rough edge: the credential is the **generic** `api_key`
  type, so a workspace with several API keys sees them listed identically, and
  the whole header value is stored (hence `Key <token>` above). A vendor-typed
  credential would be nicer UI and is deliberately not built.
- **Save Asset doesn't pass its binary through.** Its output is the library
  record as JSON, not the bytes — hence the `Load Asset` step before the
  slideshow, in *both* flows. It has nothing to do with looping.
- **No audio track.** The slideshow is silent. A follow-on preset could mix in
  a narration or music attachment without touching this one.
- **Queue-based vendor models are out of scope.** These flows call *sync*
  endpoints that return the finished result in one response. Many larger models
  are queue-only (submit → poll → fetch), which neither the HTTP node nor the
  declarative tier can express. That is the point where a code plugin genuinely
  earns its keep — a cleaner statement of when to reach for the code tier than
  the previous version of this example made.
- **No hermetic fixture.** `support-triage-suite` ships a local fixture API so
  its journey runs in CI with no credentials. There is no self-hostable
  stand-in for an image model, so this package's automated coverage validates
  the flows and installs the package, but never calls a vendor.

## Testing

```bash
# the shipped flows: validated against real node manifests, every {{ }}
# expression resolved through the real evaluator, and the package installed
uv run pytest packages/server/tests/test_topic_to_video_example_reference.py

# the slideshow preset the video step depends on (needs ffmpeg on PATH)
uv run pytest packages/nodes/tests/test_media.py -k slideshow
```

Those tests read the **shipped YAML**, never a copy — a flow that drifts from
the palette, or an expression whose subscript path is wrong, fails there rather
than three paid vendor calls into a run.
