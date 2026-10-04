# End users and privacy

*For: Builders shipping Tamtree-backed experiences to their own users ·
Assumes: [Workspaces and access](../../user-guide/workspace/members-and-access.md) for the other kind of
identity.*

## What it is

There are two identities in Tamtree and conflating them causes real problems:

| | **User** | **End user** |
|---|---|---|
| Who | someone who logs into the studio | someone your workflows serve |
| Belongs to | one or more workspaces, with a role | one workspace, no role |
| Authenticates | yes — session, role, permissions | no — they never see Tamtree |
| Example | you, your teammates | a visitor chatting with your embedded widget |

An **end user** is a stable identity for widget visitors, API callers and
channel participants. It is what makes per-person memory possible, and it is the
subject of a GDPR erase.

## When you'd use it

- **Per-person memory.** An agent that should remember a returning visitor needs
  something durable to hang that memory on.
- **Answering a deletion request.** "Delete everything you hold about me" needs a
  subject, and this is it.
- **Joining up one person across channels** — the same human as an anonymous
  widget visitor on Monday and a signed-in email address on Friday.

## How identity resolution works

An end user is resolved **get-or-create**, keyed by `(channel, external_id)` — a
widget visitor id, a Slack user id, an email address. The identities a person
appears under are separate rows, so one end user can carry several.

```
POST /api/end-users              create
GET  /api/end-users              list
GET  /api/end-users/{id}         read
POST /api/end-users/{id}/merge   fold one identity into another
```

**Merge is the interesting one.** It re-points everything that references the
source identity — conversations, channel identities, per-user agent memories —
onto the target and deletes the source. That is how an anonymous visitor who
later signs in becomes one memory subject rather than two half-remembered ones.

## Erasing a subject

```
POST /api/privacy/erase/{end_user_id}
```

One endpoint, and it is deliberately thorough. The fan-out is two-part because
one store is not reachable from the API process at all:

**Synchronously**, in one transaction scoped to the workspace: the subject's
runs and their steps, their conversations, their identity rows, and the
`end_users` row itself. Then the runs' object-store payloads, their per-user
agent memories, and any knowledge-base documents you name.

**Dispatched to a worker**: the conversation checkpoints live in a schema the
API role cannot reach by design, so a workflow on the AI worker erases those.

Two things you have to supply, because Tamtree cannot infer them:

- **Knowledge-base documents.** KB content has no per-subject linkage — a
  document does not know whose data it holds. The request body carries an
  optional list of document ids, and you are the one who knows which they are.
- **Nothing else.** Feedback rides along automatically: rows on the subject's
  runs cascade, and rows carrying their id on other runs are deleted explicitly,
  because a feedback comment is subject content.

The erase is recorded as a `privacy.erase` audit event.

## Gotchas

- **An erase is not reversible and there is no dry run.** Resolve the subject
  first, confirm it is the right one, then erase.
- **Deletion is asynchronous in part.** The synchronous half returns before the
  worker has erased conversation checkpoints. If you need to certify completion
  to a regulator, wait for the dispatched half rather than the API response.
- **End users are workspace-scoped.** The same human interacting with two of
  your workspaces is two end users, and an erase in one does not touch the
  other. That is the tenancy boundary doing its job, but it means a
  company-wide deletion request is one call per workspace.
- **Do not reuse an end user as an auth subject.** They carry no role and no
  permissions; authentication for your own users is your application's job.
- **Merging is one-way.** There is no unmerge.

## See also

- **[Workspaces and access](../../user-guide/workspace/members-and-access.md)** — users, roles, and the
  tenancy boundary an end user sits inside.
- **[Embeddable widget](../../user-guide/workspace/widget.md)** — where anonymous visitor identities
  usually come from.
- **[API reference](../connect/api.md)** — authentication for the calls above.
