# Members and access

Add people to a workspace, choose what each of them can do, and remove them when they leave.

!!! info "Before you start"
    For admins and owners of a workspace. Managing members needs the admin [role](../../get-started/key-ideas.md#member-and-role); only an owner can make someone an admin or owner. Takes about 5 minutes.

## What it is

A [workspace](../../get-started/key-ideas.md#workspace) holds everything you build. Every workflow, agent, run, credential and document belongs to exactly one workspace, and nothing crosses between them.

A user is a person with a Tamtree account. A member is that person's place in one workspace, with a role. The same person can be an owner in one workspace and a viewer in another.

```mermaid
flowchart LR
    U["Ada<br/>(one account)"] -- "owner" --> W1["Workspace: Support"]
    U -- "viewer" --> W2["Workspace: Finance"]
```

## The four roles

Each role can do everything the one before it can, and more.

| Role | Can |
|---|---|
| viewer | See everything: workflows, agents, run traces and settings. Credential lists never show secrets, so this is safe. |
| editor | Build and ship: workflows, agents, skills, personas, knowledge bases, evaluations and suggested fixes; test runs; publish and turn on workflows; credentials and OAuth sign-ins; crew conversations. |
| admin | Set up the workspace: models, model collections, trust rules, budgets, plugins, MCP servers, the evaluation grading model, erasing a person's data, members, API keys, the audit log and workspace settings. |
| owner | Delete things for good, including the workspace; manage other admins and owners; and settings that affect the whole Tamtree instance. |

Two more rules:

- Only an owner can make someone an admin or owner, or take that away, including through an invite. An admin cannot create an owner invite.
- The last owner can be neither demoted nor removed, so there is always someone who can let people back in.

!!! note "No workspace role"
    A member can also have **no workspace role**. On its own that allows nothing: such a member can sign in, but Tamtree refuses them every page and action above, and they see a page saying they have no access. It is for people whose access comes from an installed feature instead, such as access to one project only, or a feature built for people outside your team. That feature decides what they can see. The role menus do not offer it; if a member has it, their row shows **No workspace role**, and you can change it like any other role.

!!! note "An editor can publish"
    Publishing is not limited by role, because the [evaluations](../runs/evals.md) are the real safety net: a version cannot go live unless it passes every suite attached to the workflow. The role controls who may publish; the evaluations control whether the change is good enough.

## Add people

Open **Settings → Members**. The table lists each person, their role and when they joined.

There are two ways to add someone:

- **Add an existing account**: if they already have a Tamtree account, enter the *Email of an existing account*, pick a *Role*, and click **Add member**.
- **Invite links**: enter their *Email* and a *Role*, and click **Create invite**. Send them the link. It is shown only once, works a single time, and expires. They use it when they register or sign in.

*Pending invites* lists invites not yet used, with their role and expiry. **Revoke** cancels one.

## Change a role or remove someone

Use the role menu on the person's row to change their role, or **Remove** to take them out of the workspace. To leave a workspace yourself, use **Leave workspace** on your own row.

A change takes effect at once. Tamtree signs the person out everywhere, and their next click asks them to sign in again with the new role.

## Good to know

- A viewer can read run traces. If your runs carry sensitive data, a role is not the right protection; [trust rules](../agents-and-ai/personas-and-policies.md) that hide personal data are.
- Your operator may have turned off creating new workspaces, so do not assume members can make their own.
- Deleting a workspace is permanent and only an owner can do it. There is no way to undo it. It is under **Settings → Workspace** as **Delete workspace…**, and you must type the workspace's name to confirm.
- API keys are separate from members. A key has permissions of its own, not a role; see [Settings](settings.md#api-keys).
- The people your widget or app serves are not members. They are [end users](../../get-started/key-ideas.md#end-user), covered in [End users and privacy](../../developer-guide/embed/end-users-and-privacy.md).

## Next

- [Settings](settings.md) covers the rest of the workspace's settings.
- [Credentials](credentials/index.md) covers the accounts and keys your workflows sign in with.
