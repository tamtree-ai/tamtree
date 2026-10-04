# End users and privacy

Give each person your product serves a stable identity in Tamtree, so agents can remember them, and erase everything about one of them when asked.

!!! info "Before you start"
    For developers building products on Tamtree for their own users. [Members and access](../../user-guide/workspace/members-and-access.md) covers the other kind of identity, the people who use Tamtree itself. Erasing a person's data needs the admin role. Takes about 10 minutes.

## What it is

Tamtree has two kinds of identity. Mixing them up causes real problems:

| | User | End user |
|---|---|---|
| Who | someone who signs in to the Tamtree app | someone your workflows serve |
| Belongs to | one or more workspaces, with a role | one workspace, with no role |
| Signs in | yes: a session, a role, permissions | no: they never see Tamtree |
| Example | you and your teammates | a visitor chatting with your website's widget |

An [end user](../../get-started/key-ideas.md#end-user) is a lasting identity for widget visitors, API callers and people in chat channels. It is what lets an agent remember a person, and it is what a data-erasure request (such as one under GDPR) applies to.

```mermaid
flowchart LR
    W["Widget visitor id"] --> E(("End user"))
    S["Slack user id"] --> E
    M["Email address"] --> E
    E --> C["Conversations"]
    E --> R["Runs"]
    E --> Mem["Agent memories"]
```

## When to use it

- An agent should remember a returning visitor, and needs something lasting to attach that memory to.
- Someone asks you to delete everything you hold about them, and you need to say whose data that is.
- The same person appears in several places, such as an anonymous widget visitor on Monday and a signed-in email address on Friday, and you want them treated as one person.

## How Tamtree finds or creates an end user

Tamtree looks up an end user by channel and id (`(channel, external_id)`), such as a widget visitor id, a Slack user id or an email address, and creates one if none exists. Each identity a person uses is a separate row, so one end user can have several.

```
POST /api/end-users              create
GET  /api/end-users              list
GET  /api/end-users/{id}         read
POST /api/end-users/{id}/merge   fold one identity into another
```

Merging moves everything that points at the source end user (conversations, channel identities and per-person agent memories) to the target, then deletes the source. That is how an anonymous visitor who later signs in becomes one person with one memory, instead of two people each half remembered.

## Erase a person's data

```
POST /api/privacy/erase/{end_user_id}
```

This one call is deliberately thorough. It works in two parts, because one store cannot be reached from the API process at all.

At once, in one transaction within the workspace, it deletes the person's runs and their steps, their conversations, their identity rows and the end user record itself. Then it deletes the runs' stored data, the person's agent memories, and any knowledge base documents you name.

Then a worker deletes the saved state of their conversations. That state lives in a database schema the API cannot reach on purpose, so a workflow on the AI worker erases it.

Only one thing has to come from you: which knowledge base documents to delete. A document does not record whose data it holds, so the request body takes an optional list of document ids, and you are the one who knows which they are. Everything else goes automatically, including feedback: ratings on the person's runs go with the runs, and ratings carrying their id on other runs are deleted too, because a feedback comment is their content.

Every erase is recorded in the audit log as `privacy.erase`.

## Things to know

- An erase cannot be undone, and there is no trial run. Look up the person first, check it is the right one, then erase.
- Part of the deletion happens later. The call returns before the worker has deleted the conversation state. If you need to confirm completion to a regulator, wait for the worker's part, not the API's answer.
- End users belong to one workspace. The same person using two of your workspaces is two end users, and erasing one does not touch the other. That keeps workspaces separate, but it means a company-wide deletion request takes one call per workspace.
- Do not use an end user to sign people in to your product. End users have no role and no permissions; signing in your own users is your application's job.
- Merging cannot be undone.

## Next

- [Members and access](../../user-guide/workspace/members-and-access.md) covers Tamtree's own users and roles.
- [Embedding the widget](widget-embed.md) is where anonymous visitor identities usually come from.
- [API](../connect/api.md) covers authentication. The endpoints on this page are on `/api/*`, the app's own interface.
