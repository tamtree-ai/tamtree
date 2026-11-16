# Personas and trust rules

Give agents a consistent voice with personas, and use trust rules to check what agents say before anyone sees it.

!!! info "Before you start"
    For people who set up agents. Any editor can create personas and write advisory rules. Turning on built-in checks and making a rule mandatory need the admin or owner [role](../../get-started/key-ideas.md#member-and-role). Takes about 15 minutes.

## Personas

A [persona](../../get-started/key-ideas.md#persona) is a voice and brand profile: how an agent sounds. Write it once and let several agents speak in it, so your support agent and your sales agent sound like the same company.

1. Open **Personas** in the left menu and click **Add persona**.
2. Under *The voice*, give it a *Name*, such as *Support voice*, and write the *Persona text*: describe how the agent should sound, with examples, in Markdown.
3. Click **Create persona**.
4. On each agent that should use it, open *Voice & rules* and pick the persona under *Persona — how it sounds*. <!-- docs-lint: quote -->

A persona's page shows its *Version* and, under *Spoken by*, the agents that use it.

## Trust rules

Trust rules live on the **Trust** page, in the left menu. There are two kinds: built-in checks that you turn on, and rules you write yourself in plain words. The app also calls a rule you write a policy; on an agent's page they appear under *Optional policies* and *Always applied*.

```mermaid
flowchart LR
    A["Agent writes<br/>a reply"] --> C{"Trust rules<br/>check it"}
    C -- "fine" --> U["Reply goes out"]
    C -- "problem" --> O["Redact, block,<br/>regenerate, ask a human…"]
```

### Set up the AI reviewer first

Some checks, such as the *Deep prompt-trick check*, use an AI model to review replies. Until a model is chosen, the Trust page shows *Your AI reviewer isn't set up yet*. Pick a model profile under *Choose a model* and click **Use “{profile}”**.

### Turn on a built-in check

1. On **Trust**, click **Add a rule**.
2. Under *What kind of rule?*, choose **Turn on a check**.
3. Under *Pick checks to turn on*, choose from the list, then *Review & save* and click **Turn on**.

The built-in checks:

| Check | What it does |
|---|---|
| Hide personal data | Hides emails, phone numbers and card numbers before the model or the customer sees them. |
| Block prompt tricks | Stops "Ignore your instructions…" and similar attempts to manipulate an agent. |
| Deep prompt-trick check | An AI reviewer looks again for manipulation the quick check can miss. |
| Keep structured replies valid | A malformed structured reply gets one retry, then is blocked. |
| Oversized inputs | Rejects suspiciously large messages before they cost anything. |
| Inappropriate content | Pulls back harmful or off-brand replies and tells a person. |
| Answers must match your documents | Flags replies that claim things your [knowledge bases](knowledge-bases.md) do not say. |
| Follows your policies | Checks replies against your workspace's written rules. |

Plugins, extensions your operator installs, can add more checks.

### Write your own rule

1. On **Trust**, click **Add a rule** and, under *What kind of rule?*, choose **Write a rule**.
2. *Start from a template*, or start blank.
3. *Write it*: give it a *Name* and the *Rule text*, in plain words, such as "Never promise a delivery date." Pick its *Enforcement* (see below).
4. *Test it & save*: paste a *Sample reply to test against* and click **Run test** to see whether the rule catches it. Testing is optional.
5. Click **Save rule**.

### Mandatory or advisory

| Enforcement | Applies to |
|---|---|
| Advisory | Only the agents you add it to, under *Optional policies* in the agent's *Voice & rules*. Teams can leave an agent out. |
| Mandatory | Every agent in the workspace, with no way to opt out. It shows on each agent under *Always applied*. |

Only owners and admins can make a rule mandatory.

### What happens when a rule catches something

Each check you have turned on is listed on the Trust page under *Your rules*, with an on/off switch and a menu that sets what happens when it catches something:

| Outcome | What happens |
|---|---|
| Default | The check does what it normally does, which for most checks is to redact or block, not allow. |
| Allow | Lets the reply through. |
| Redact | Hides the problem part. |
| Block | Stops the reply. |
| Regenerate | Has the agent write the reply again. |
| Ask a human | Sends it to a person to decide. |
| Flag | Lets it through but marks it for review. |
| Retract | Pulls the reply back, then has the agent write it again. |

Rules are grouped on the Trust page under *Voice & brand*, *Safety & privacy* and *Quality & accuracy*. The page also shows recent activity, what the rules caught, and the history of changes to them. Open a rule to see its text, its *History*, *How it's enforced* and what it *Applies to*.

## Next

- [Agents](agents.md) shows where personas and rules are attached.
- [Stopping to ask a person](../runs/approvals.md) covers approvals inside a workflow, which work alongside *Ask a human*.
