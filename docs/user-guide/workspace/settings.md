# Settings

Find and change your workspace's settings: its name, members, API keys, model prices, what code may reach, templates and the audit log.

!!! info "Before you start"
    For admins and owners of a workspace. Most settings need the admin [role](../../get-started/key-ideas.md#member-and-role). Takes about 10 minutes to read.

## What it is

**Settings** in the left menu opens the workspace's settings. Each section has its own page:

| Section | What it holds |
|---|---|
| Workspace | The workspace's name, and deleting it. |
| Members | Who is in the workspace, their roles, and invites. See [Members and access](members-and-access.md). |
| API keys | Keys that let your own programs call Tamtree. |
| Model pricing | What each model costs, and which ones have no price. See [Model prices](../models/model-prices.md). |
| Code security | Which websites Code steps may reach, and whether agents may run code. |
| Community catalog | Whether this workspace sees templates from vendors and the community. |
| Audit log | Every important change: what, who and when. |
| Email | The mail server Tamtree sends this workspace's email through. |
| Budgets | The monthly spending cap. See [Budgets](../runs/budgets.md). |
| Observability | What the workspace records about runs, and where it goes. See [Watching your workflows run](../runs/watching-runs.md#what-the-workspace-records). |

## Workspace

Change the *Name* and click **Save changes**.

**Delete workspace…** deletes the workspace and everything in it, for good. Only an owner can do it, and you must type the workspace's name to confirm.

## API keys

An API key lets a program, such as your own app or an integration like Zapier, call Tamtree's `/v1` API for this workspace.

1. Give the key a *Name*, such as *Zapier integration*.
2. Under *What can this key do?*, pick its permissions:

    | Permission | Lets the key |
    |---|---|
    | Run workflows | start runs |
    | Read runs | read runs and their results |
    | Manage workflows | create and change workflows |
    | Read spend | read usage and costs |
    | Download run files | download files that runs produced |
    | Read Apps | read Apps |
    | Publish App versions | publish new versions of Apps |
    | Full access | everything |

3. Click **Create key**. Copy the key straight away: Tamtree shows the full key only once and cannot show it again.

Give each key only the permissions it needs. Each key shows *Active* or *Revoked*; **Revoke** stops it working at once. There is no expiry date to set when you create a key. [API](../../developer-guide/connect/api.md) explains how programs use a key.

## Code security

Under *Code internet access*, choose which websites Code steps may reach. By default they can reach any website. Turn off *Allow full internet access* and list the *Allowed websites*, such as `api.example.com` or `hooks.slack.com`, to limit them to those.

Under *Agents running code*, *Agents may run code* lets agents use the *Run code* built-in tool. It is off until you turn it on, and the change is saved at once and recorded in the audit log. Turning it off stops agents that already have *Run code* at their next program. See [Run code](../agents-and-ai/tools-and-mcp.md#run-code).

## Community catalog

Turn on *Community catalog* to see templates published by vendors and the community on the **Templates** page, as well as Tamtree's own and your workspace's. Turning it on sends nothing about your workspace anywhere. *Registry URL (advanced)* points at a different catalog, such as your company's own copy.

## Email

Tamtree sends email through an SMTP server you choose: the link that confirms a new email address, and the [notification emails](#notification-emails) members ask for. Enter the *Server*, *Port*, *Security*, *Username*, *Password* and the *From* name and address from your email provider, click **Save changes**, then **Send test email** to send yourself a test. The password is never shown again; leave it empty when you change something else to keep it.

If the person who runs your Tamtree installation has set a mail server for the whole installation, the section says *Using this installation's mail server* and shows its From address. Enter your own server to send from your own domain instead. Without either, nobody in the workspace can change their email address, and no notification emails are sent.

### Notification emails

Each member chooses on their account page (click your name at the bottom of the left menu) which emails they get:

- *A run is waiting for approval*: a run of a published workflow stopped for a person to review it.
- *A run fails*: a run of a published workflow failed. At most one email per workflow each hour.

Both are on until turned off, and *Send me notifications* turns them all off. Only members who can run the workflow get them, so viewers do not. Test runs from the editor never send one, and nothing older than an hour is sent.

## Audit log

The audit log lists every important change in the workspace, with columns *Action*, *Who*, *Target*, *Outcome* and *When*. Approval decisions, and changes to trust rules and to observability settings, are among the things it records.

## Next

- [Members and access](members-and-access.md) covers roles and invites.
- [Installing a template](install-a-template.md) uses the community catalog.
