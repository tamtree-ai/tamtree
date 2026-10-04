# Watching your workflows run

Tamtree records everything your workflows and agents do — every step, every model call, every
guardrail decision — and keeps it **on your own machines**. Nothing is ever sent anywhere unless
your operator explicitly connects an external platform (see §8). This guide walks through every
place you can see what happened, from the big picture down to a single prompt.

Operators wiring up an external platform want `deploy/observability/README.md` too — it has the
environment variables and a local Jaeger to try them against.

---

## 1. The big picture: five places to look

| When you want to know… | Go to |
|---|---|
| "How is everything doing this month?" — spend, activity, quality | **Dashboard** (§2) |
| "Which runs happened, and which failed?" | **Runs** (§3) |
| "What exactly did this run do?" — steps, timing, agent reasoning, prompts | **Run detail** (§4) |
| "What is this run doing *right now*?" | **Live view** on any running run (§5) |
| "Is anything drifting or getting blocked?" — guardrails, quality, feedback | **Dashboard quality tiles + Guardrails page** (§6) |

Operators and platform teams get two more: a Prometheus metrics endpoint and OpenTelemetry
trace export to any external platform (§8).

## 2. The dashboard
**Dashboard** shows your workspace at a glance for a chosen window (7/30/90 days): runs and
failures over time, spend (tokens and cost, by model and by workflow), run durations, and the
quality score of your published workflows from ongoing automatic checks. It answers "is
everything healthy?" — when something looks off, click through to Runs to find the culprit.

## 3. The runs list: find the run you care about

**Runs** lists every execution in your workspace. You can now narrow it down:

- **Status** — everything, only failures, still running, waiting for a person, cancelled.
- **Workflow** — just one workflow's runs.
- **When** — the last 7, 30 or 90 days, or any time. The list defaults to the last 30 days.
- **Only runs that failed** — a one-click shortcut over the status filter.
- **Cost and duration columns** — spot the expensive or slow ones at a glance.

Filters live in the page address, so you can bookmark "failures in the last week" or paste the
link to a teammate and they'll see exactly the same view. The back button walks your filters the
same way it walks pages.

A run that is still going shows no cost yet — it totals up when it ends, and showing `$0.00`
before that would be telling you it was free.

## 4. Run detail: the full story of one run

Open any run and you get the complete story, whether it finished seconds or months ago.

![A workflow run's detail page: progress, duration and usage tiles, a per-step timeline bar, the step-by-step list on the left, and one step's output on the right](../../assets/screenshots/run-detail-light.png#only-light)
![A workflow run's detail page: progress, duration and usage tiles, a per-step timeline bar, the step-by-step list on the left, and one step's output on the right](../../assets/screenshots/run-detail-dark.png#only-dark)

**Two shapes of run, two shapes of story.** A **workflow** run is a sequence of steps, so it gets
a timeline and a step list. A **crew** run is one agent loop rather than a series of nodes — it
records no steps at all — so it skips both and leads with the agent's own trace (§4.3). The
header, the usage totals, and the trace work the same either way.

### 4.1 The timeline

For a workflow run, a timeline at the top shows every step as a bar: when it started, how long it
took, and its color shows how it ended (green finished, red failed, grey skipped). Long bars are
your slow steps; the red bar is where things stopped. Click any bar to inspect that step. A step
whose duration was never measured gets a marker rather than a bar — a bar would be claiming a
length nobody recorded.

Below it, the header sums up the run: how many steps, total time, **total tokens and cost**, and
which version of the workflow ran.

Crew runs have no steps to lay out, so they have no timeline — nothing is missing, there is just
no wall-clock to apportion.

### 4.2 Steps

Each step row shows the node, its duration, and — for steps that called a model — **which model,
how many tokens, and what it cost**. Selecting a step opens the inspector:

- **What came back** — the step's output items, exactly as the next step received them.
- **What went wrong** — for failed steps, the error in plain language.
- **What the agent did** — for agent and crew steps, the reasoning trace (§4.3).
- **Fix it from here** — "Add to eval suite" turns this step into a repeatable test;
  "Suggest a fix" proposes an instruction change that goes through the normal publish gate.

### 4.3 The agent trace: what the agent did, and why

Agents aren't a black box. The **"What the agent did"** panel replays the agent's work, iteration
by iteration. On a crew run it sits at the top of the page, since the whole run is one agent's
work; on a workflow run it lives inside the inspector for each agent or crew step.

- **Thinking** — a short summary of what the agent decided to do next.
- **Action** — the tool it called or the crew member it handed work to.
- **Result** — what came back, summarized.
- **Guardrails** — any rule that fired, and what it did (redacted, blocked, escalated…).
- **Waiting for you** — points where the run paused for a person, and what it asked.

In crew runs, every entry is labeled with the member who did it, so you can follow each
teammate's thread separately.

**Model calls** appear in the trace with their model, tokens, cost, and duration. If **prompt
capture** is on for your workspace (§7), a **"View prompt & response"** button opens the exact
messages sent to the model and the exact reply — the ground truth when you're debugging why an
agent said something strange. If capture is off, you'll see:
*"Prompt capture is off for this workspace — turn it on in Settings → Observability to see full
prompts here."*

> Runs executed before this release, or past your retention window (§7), show
> *"No agent trace was recorded for this run."* — the step list and outputs still work.

## 5. Watching a run live

Open a run while it's still working and the page follows along in real time: steps appear as
they start, the timeline grows, token and cost totals tick upward, and agent trace entries
stream in as the agent thinks and acts. No refreshing. (Chat-style crews additionally stream
their words token-by-token on the chat surface, as before.)

## 6. Quality signals in the same story

Observability isn't just "did it run" — it's "was it any good":

- **Guardrail events** show up inline in the agent trace (§4.3) and on the Guardrails page's
  event feed, so a "why was this blocked?" question is one click deep.
- **Automatic quality checks** sample your production runs, score them, and raise a drift alert
  on the dashboard if a workflow's quality slips below the score it was published with.
- **The feedback loop:** thumbs-down feedback from users auto-seeds test cases; from any run
  step you can add a test case or propose a fix — and no fix reaches production without passing
  the eval gate.

## 7. Privacy, retention, and who sees what

Tamtree's defaults are deliberately conservative:

- **Nothing leaves your infrastructure.** All the surfaces above are local. External export (§8)
  only happens when your operator configures it — there is no phone-home of any kind.
- **Prompt capture is off by default.** Turning it on (Settings → Observability, admins only)
  stores each model call's full prompt and response for the trace viewer. Anyone who can see a
  run's step outputs can then see its prompts — turn it on only if that's acceptable for the
  data your workflows handle.
- **Retention:** the detailed trace (agent reasoning + captured prompts) is kept for a
  configurable number of days (default 30, up to 365), then deleted automatically. Runs, steps,
  outputs, costs, and audit records follow their own, longer lifecycle.
- **Right to erasure:** a GDPR erase for a person removes their runs' traces and captured
  prompts along with everything else.
- **Audit:** changing any observability setting is itself recorded in the audit log.

## 8. Connecting an external observability platform (operators)

Tamtree speaks **OpenTelemetry**, the industry standard — a run exports as one trace: the run,
its steps, and each model call as nested spans, with token counts and cost attached (GenAI
semantic conventions). That means any OTLP-compatible platform works, with **no vendor-specific
code**: Langfuse, Grafana Tempo, Jaeger, Datadog, Arize Phoenix, Honeycomb, and others.

Export is configured by the **operator via environment variables** on the API and worker
processes, because it controls data egress:

```sh
# Generic OTLP (works for every platform below)
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318
OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer <token>"   # if your platform needs auth
OTEL_SERVICE_NAME=tamtree
```

Recipes (same mechanism, different endpoint/headers — also shown on Settings → Observability):

| Platform | Endpoint | Headers |
|---|---|---|
| **Jaeger** (local, try-it-out) | `http://localhost:4318` | — (see `deploy/observability/docker-compose.jaeger.yml`) |
| **Grafana Tempo / Cloud** | your Tempo OTLP URL | `authorization=Basic <instance:token>` |
| **Langfuse** | `https://<host>/api/public/otel` | `authorization=Basic <base64 pk:sk>` |
| **Datadog** | your Agent/intake OTLP URL | `dd-api-key=<key>` |

Notes:

- **`OTEL_EXPORTER_OTLP_ENDPOINT` is a base URL, not the full one.** Tamtree appends the
  `/v1/traces` path for you, which is what the OpenTelemetry spec says that variable means — so
  give it `http://collector:4318`, not `http://collector:4318/v1/traces`. If your platform needs
  an exact URL instead, set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`: that one is used verbatim and
  takes precedence.
- **Both processes need the environment.** The API records the run's closing span; the worker
  records the steps and the model calls. Set it on only one and you will get half a trace.
- **Prompt text is a second, separate opt-in.** Even with capture on (§7), prompt/response
  content is only attached to exported spans when the operator also sets
  `TAMTREE_OTEL_CONTENT=1`. Token counts, costs, and timings always export; words don't unless
  you say so twice.
- **Settings → Observability** shows every workspace what's configured (platform and host only —
  never credentials), when the last export happened and whether it succeeded, and offers a
  **"Send a test trace"** button so you can verify the connection end-to-end. When nothing is
  configured it simply says: *"Traces stay on this machine until your operator connects a
  platform."* — that's the intended default, not a problem.
- **Metrics:** every API and worker process serves Prometheus metrics at `/metrics` — runs by
  status, step counts, token and cost counters, run-duration histogram, and trace-export
  health. Point your Prometheus/Grafana at it; the Jaeger compose file in
  `deploy/observability/` is the quickest full local setup.
- **Something more exotic?** Plugins can register additional exporters (entry-point group
  `tamtree.telemetry_exporters`) and are selected the same way:
  `OTEL_TRACES_EXPORTER=<plugin-name>`.

### 8.1 Letting each workspace choose its own platform (operators)

Everything above is one destination for the whole installation. If your workspaces belong to
different teams — or different customers — each can instead send **its own** traces to **its
own** platform, without you holding every team's credentials.

This is off until you turn it on, because it changes who may send data off the box:

```sh
TAMTREE_WORKSPACE_EXPORT=1     # on the API and the worker
```

The flag exports nothing by itself. It makes **Settings → Observability → Workspace connectors**
available to workspace **admins**, who then add a destination of their own. Three separate yeses
stand between a span and a vendor: yours (this flag), the workspace admin's (a saved, enabled
connector), and — on a hosted plan — the `workspace_observability_export` entitlement.

An admin picks a **preset** (Langfuse, LangSmith, Datadog, Honeycomb, Grafana Tempo, or plain
OTLP), an endpoint, and a credential from the workspace's own credential store. The credential is
envelope-encrypted like every other one, decrypted only inside the processes that export, and
never shown back: the UI and the audit log record the endpoint **host** only.

Guard rails worth knowing about:

- **Endpoints are validated as egress.** https is required outside dev, and an endpoint that
  resolves to a private, loopback, link-local, or cloud-metadata address is refused — at save
  time *and* again when the exporter is built, because DNS can change in between.
- **One workspace cannot affect another.** Every connector gets its own queue and its own
  thread, so a collector that is down, slow, or hostile delays its own backlog and nothing
  else — and never touches the run that produced the span.
- **Your own exporter is unaffected.** The operator pipeline in §8 keeps receiving exactly what
  it received before, including prompt text only under `TAMTREE_OTEL_CONTENT`.
- **Prompt text is still a separate yes,** now per connector: an admin must turn on *Include
  prompt text* for that destination, and it can only carry text the workspace was already
  capturing (§7). With it off, spans, timings, tokens and verdicts export — words do not.
- **Changes take up to a minute** to reach every API and worker process.
- **Every change is audited** (`observability.connector.created` / `.updated` / `.deleted`), and
  only admins may read the connector list at all.

Unset `TAMTREE_WORKSPACE_EXPORT` and the surface disappears and workspace export stops
immediately. Saved connectors are kept, and resume if you turn it back on.

## 9. Questions you'll probably ask

**Why can't I see prompts on an old run after turning capture on?** Capture applies from the
moment it's enabled — earlier runs were executed without storing prompts, so there's nothing to
show.

**Why did my agent trace disappear after a month?** Your workspace's trace retention window
(§7) removed it. The run, its steps, outputs, and costs are still there; raise the retention
window if you need reasoning traces for longer.

**Does any of this slow my runs down?** No meaningful cost: trace events are written in the
background off the run's critical path, and a storage or export hiccup never fails a run —
observability is designed to degrade silently rather than break your workflows.

**Who can turn prompt capture on?** Workspace admins only, and the change is audit-logged.

**Can different workspaces export to different platforms?** Yes, once your operator turns it on
(§8.1). Until then export is per-installation, which stays the default because egress is an
operator's call to make. Workspaces always independently control prompt capture and retention.

**We use [platform X] — is there a connector?** If it accepts OpenTelemetry (almost all do), it
works. There is deliberately no per-vendor *code* to install or maintain: the presets in §8.1 are
data — an endpoint shape and an auth-header recipe — interpreted by the one OpenTelemetry
exporter, so a platform that is not in the list still works through the plain OTLP option.

**Who can point a workspace at a vendor?** Workspace admins, and only where the operator has
enabled workspace connectors. Viewers and editors cannot see the connector list at all, every
change is audit-logged, and no credential or full endpoint URL is ever shown back — not even to
the admin who entered it.
