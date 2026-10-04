# Key ideas

Use this page to look up any Tamtree term. Every guide links its terms back here the first time it uses them.

!!! info "Before you start"
    For anyone. Read [What is Tamtree](index.md) first if you have not. About 10 minutes to read through, or jump to the term you need.

## Building workflows

### Workflow

A series of steps that Tamtree runs to do one job. A workflow is either a [pipeline](#pipeline) or a [crew](#crew). The app lists them on the Workflows page.

### Pipeline

A workflow that runs fixed steps in the order you draw them. The app calls this kind "Step by step". A pipeline never loops back to an earlier step. To repeat work, you use a Loop step or hand the job to a crew.

### Crew

A workflow led by an AI [agent](#agent). The lead agent decides what to do next as it goes, and can hand parts of the job to the other agents in the crew, called members. The app calls this kind "AI crew".

### Step

One box on a workflow's canvas. Each step does one thing, such as fetch a web page, set some fields, ask a model a question, or send a message. Developer pages call steps nodes; it is the same thing.

### Branch

A path through a pipeline that starts where a step splits the workflow. An If step, for example, has a `true` branch and a `false` branch, and each item goes down one of them. A step on a branch that receives no items does not run.

### Trigger

The first step of every workflow. It decides when a [run](#run) starts:

| Trigger | Starts a run when |
|---|---|
| Manual Trigger | you click Run, or start it from the command line or the API |
| Webhook Trigger | another system sends a web request to the workflow's address |
| Schedule Trigger | a time you set comes round |
| Poll for new data | a web address you name has something new |
| Sub-workflow Trigger | another workflow runs this one as a step |
| Chat / Crew | a message arrives in a conversation (crews only) |

### Item

One piece of data moving through a pipeline, such as one row, one email or one customer. Each step receives a list of items and passes a list of items to the next step. One item holding a list of 50 rows is different from 50 items, and each step expects one or the other.

### Expression

A value written in double curly brackets, such as `{{ $json['email'] }}`, in a step's settings. Tamtree works it out separately for each item, just before the step runs, so a step can use data from the steps before it.

### Composer

The chat panel in the workflow editor. You describe a change in plain words, and the Composer proposes the steps. Nothing changes on the canvas until you apply the proposal. The Composer needs a [model profile](#model-profile) to work.

### Publish and activate

A workflow you are editing is a draft. Publishing saves the current draft as a published version, separate from the draft you keep editing. Activating turns on the trigger: until a workflow is published and activated, its webhook does not answer and its schedule does not fire. Clicking Run in the editor runs the draft.

### Template

A ready-made setup you install into your workspace. A template brings a working workflow plus the agents and skills it needs, all as drafts you can change. It never carries anyone's credentials or model profiles; when you install it, you pick your own.

### Slot

A placeholder in a [template](#template) for something the person installing it must supply from their own workspace, such as a credential, a model or an MCP server. Installing a template means connecting each slot.

### Declarative extension

A new connector, step or trigger described entirely in YAML, which Tamtree's shared runtime runs. It needs no code and no restart, so it works on Tamtree Cloud.

### Plugin

A Python package that adds steps, tools or other extensions and runs inside Tamtree's own processes. An operator installs it into the server image, so it works on self-hosted instances.

## Running workflows

### Run

One start of a workflow, from its trigger to its last step. Tamtree records every run step by step, so you can see what each step received and produced. The Runs page lists them.

### Approval

A step that pauses a run and asks a person to approve or reject what happens next. The run waits, without using any resources, until someone answers or the time limit runs out. If nobody answers in time, the default is to reject.

### Evaluation

A set of test runs that score a workflow's answers. You can require a new version of a workflow to pass them before it goes live. The app lists them on the Evaluations page.

### Budget

The amount a workspace may spend on AI models each month. When the workspace reaches its cap, AI work pauses.

### Feedback and suggested fixes

Feedback is what real users think of an agent's answers. A suggested fix is a change to an agent's instructions, worked out from real runs, that you can apply to a draft.

## AI

### Agent

An AI helper you set up once and reuse. An agent has instructions, a model, and the tools, skills and documents it may use. Several crews can share one agent. When you change it, every crew that uses it picks up the change on its next run.

### Model profile

The link between Tamtree and an AI model. It holds which provider to call, which model to ask for, the key that lets you in, and what the model is for. Every agent and AI step calls a model through a model profile, and your workspace pays the provider directly.

### Skill

Written know-how an agent follows, such as a refund policy, a house style or a checklist. You write it once and attach it to any agent that needs it.

### Persona

A voice and brand profile an agent can speak in.

### Tool

Something an agent can do besides write text, such as call another service. Tools can come from an [MCP server](#mcp-server) or be written in code.

### MCP server

An outside service that offers tools through the Model Context Protocol. You register it by its address, and its tools appear in the agent tool picker.

### Knowledge base

A collection of your own documents that agents and workflows can search, so they can answer from your material.

### Memory

Facts an agent remembers about the people it talks to, kept between conversations.

### Trust rules

Rules that check what agents do before anyone sees the result. They are set on the Trust page.

## Your workspace

### Workspace

The space that holds everything you build: workflows, agents, runs, credentials and documents. Nothing crosses from one workspace to another.

### Member and role

A member is a person in a workspace. Their role decides what they can do. The same person can have a different role in each workspace.

| Role | Can |
|---|---|
| viewer | see everything, including runs and settings |
| editor | everything a viewer can, plus build, test, publish and activate workflows, agents and the rest |
| admin | everything an editor can, plus set up models, budgets, MCP servers, members, API keys and workspace settings |
| owner | everything an admin can, plus delete things for good and manage admins and other owners |

### Credential

A saved account login or API key that a step or agent uses to reach another service, such as Slack or a database. Tamtree stores credentials encrypted, and the Composer never sees their values.

### Operator

The person or team who runs the Tamtree servers: they install and upgrade Tamtree, set its server settings, and decide what data may leave the servers. On Tamtree Cloud that is the Tamtree team; on your own servers, it is whoever looks after them. Some guides mention settings only an operator can change.

### End user

A person who uses something you built with Tamtree, such as a chat widget on your website. End users are separate from workspace members and never sign in to Tamtree or see it.

### Widget

A chat window you can put on any website. A crew answers the messages.
