# Tamtree as an MCP server

Connect an MCP client, such as Claude Code, Claude Desktop or an IDE, to your workspace. The client can then build and test workflow drafts, run workflows, follow runs, manage skills and ask you for credentials. You can also build an MCP tool server of your own for your agents to use.

!!! info "Before you start"
    For developers. You need a workspace where you are an editor or admin, and an MCP client. To use outside tools in your own agents instead, see [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md). Takes about 15 minutes.

## What it is

Tamtree speaks the [Model Context Protocol](https://modelcontextprotocol.io) in both directions. In the app, agents use tools from outside MCP servers. In the other direction, Tamtree is itself an MCP server at `/v1/mcp`, on the same address as the [API](../connect/api.md) and with the same API keys.

```mermaid
flowchart LR
    C["MCP client<br/>(Claude Code, IDE, agent)"] -- "POST /v1/mcp<br/>Bearer API key" --> T["Tamtree"]
    T -- "tools the key's scopes allow" --> C
    T -- "every call is the matching /v1 request" --> W["Your workspace"]
```

Each tool does exactly what one `/v1` request does, with the same scope, checks and audit entry. A key that cannot make the request does not see the tool.

## Make a key for an agent

1. In the app, open **Settings → API keys**.
2. Under **Create a key**, choose **Start from: Claude / MCP**. This picks the scopes an agent needs to build and test drafts, run workflows and ask you for credentials, and sets the key to expire in 30 days.
3. Tick more scopes only if the agent needs them: `write:flows` to publish, `write:settings` to change the budget, default model or plugins, `manage:keys` to revoke keys, `read:assets` to read saved files.
4. Select **Create key** and copy the key. It is shown once.

Keep the key in your shell environment or keychain, never in a file you commit.

`/v1/mcp` refuses a key with the `admin` scope. Give an agent's key the scopes it needs instead.

## Connect Claude Code

```sh
export TAMTREE_MCP_KEY=ttk_...        # the key you just made
claude mcp add --transport http tamtree https://<your-tamtree-address>/v1/mcp \
  --header "Authorization: Bearer ${TAMTREE_MCP_KEY}"
```

Or add it to a project's `.mcp.json`, reading the key from the environment. The repository has an example at `examples/mcp/.mcp.json`:

```json
{
  "mcpServers": {
    "tamtree": {
      "type": "http",
      "url": "https://<your-tamtree-address>/v1/mcp",
      "headers": { "Authorization": "Bearer ${TAMTREE_MCP_KEY}" }
    }
  }
}
```

Claude Code asks before each tool that changes something, and can be allowed to call the read-only ones without asking. Every tool says which kind it is.

The `tamtree-builder` skill at `examples/mcp/tamtree-builder/SKILL.md` teaches an agent the build loop below. Copy it to `.claude/skills/tamtree-builder/` in your project.

## The tools

| Group | Tools | Scope |
|---|---|---|
| Catalog | `catalog_search_nodes`, `catalog_get_node`, `catalog_list_credential_types`, `templates_list` | `read:workspace` |
| Read workflows | `flows_list`, `flows_get`, `flows_draft_history` | `read:workspace` |
| Build drafts | `flows_validate`, `flows_create_draft`, `flows_update_draft`, `flows_update_node`, `flows_restore_draft`, `templates_install` | `draft:flows` |
| Test and run | `flows_test_run`, `flows_run` | `run:flow` |
| Follow runs | `runs_list`, `runs_get`, `runs_steps`, `runs_output`, `approvals_list` | `read:runs` |
| Saved files | `assets_list` | `read:assets` |
| Publish | `flows_publish` | `write:flows` |
| Skills | `skills_list`, `skills_get` / `skills_create`, `skills_update`, `skills_import_source` | `read:workspace` / `write:skills` |
| Credentials | `credentials_list` / `credentials_begin_setup`, `credentials_test`, `credentials_delete` | `read:workspace` / `write:credentials` |
| Settings | `settings_get`, `models_list` / `budgets_set`, `models_set_default`, `plugins_set_enabled` | `read:workspace` / `write:settings` |
| Keys | `keys_list`, `keys_revoke` | `manage:keys` |

### Building and testing

Every edit goes to the workflow's draft. Runs, schedules and triggers keep using the published version until a person publishes. Each edit is saved in the draft history, so `flows_restore_draft` can undo it.

- `flows_update_node` changes one step: its params are merged, so the agent sends only what changes. Use it to edit a large workflow. `flows_update_draft` replaces the whole draft.
- Both need the `revision_id` that `flows_get` returned. If someone saved the draft since, the edit is refused with `stale_draft`, and the agent reads the draft again.
- `flows_test_run` runs the draft. It is a dry run unless told otherwise: steps that post, upload, send or write outside Tamtree build their request and skip the call. Name a step in `allow_side_effects` to let it run for real. `stop_after` ends the run at a step, and `source_run_id` reuses an earlier run's outputs for the steps that do not run, for example a finished video render.

!!! warning
    `flows_run`, and `flows_test_run` with `allow_side_effects` or `dry_run: false`, start real runs that spend from your budget. A step that sends or posts does so for real.

`flows_run` and `flows_test_run` answer with a run id straight away. A run can take minutes, and an approval step can wait days, so the agent follows it with `runs_get`, `runs_steps` and `approvals_list`.

### Credentials

No tool reads or takes a secret. `credentials_begin_setup` returns a link to the app, where you type the key or sign in. The agent gives you the link and checks `credentials_list` afterwards. `credentials_list` shows names, types and whether setup is finished, never values.

### What is not exposed

Some things stay in the app, and no key can do them over MCP:

- answering an approval. `approvals_list` shows what is waiting; you decide.
- making API keys, changing members and roles, deleting the workspace or erasing personal data.
- changing guardrails, policies, export targets or the audit log.
- deleting a workflow.

## Workflows as single tools

Keys made before the agent tools existed also list one tool per published workflow, named `flow_<name>_<id>`, that runs it and waits for the result. A key made with the **Claude / MCP** preset does not list these; it uses `flows_run`.

## If something goes wrong

| Answer | Why |
|---|---|
| `401` | The key is unknown, revoked or expired, or the person who made it has left the workspace. |
| `403` with "admin-scoped keys" | Make a key that names its scopes. |
| `403` with "this Origin" | A browser page on another site called `/v1/mcp`. Clients that are not browsers send no `Origin` and are allowed. |
| A tool is missing from the list | The key lacks its scope, or the role of the person who made the key no longer allows it. |
| A call returns an error with `forbidden` | Same as above, for a call by name. |

## Revoke access

Revoke the key under **Settings → API keys**. It stops working on its next request. Removing the person who made it from the workspace also stops it. Every change an agent makes is in the audit log, marked with the key's prefix, `surface: mcp` and the person who made the key.

## Build your own MCP tool server

```sh
tamtree new tool <name> --mcp
```

This creates a working MCP server project: a sample tool with typed inputs, a pytest skeleton, and a debugger launch setup. Run it anywhere your Tamtree can reach, then connect it in the app as an MCP server; see [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md).

On a hosted instance, this is the supported way to give agents custom tools, because the server is your own process and no code is loaded into a shared one. [What runs where](../package/what-runs-where.md) explains why.

## Next

- [API](../connect/api.md) covers keys, scopes and limits.
- [Custom tools](custom-tools.md) compares MCP servers with tools that run inside Tamtree.

??? note "Why it works this way"
    Each tool calls the same code as its `/v1` request, inside the server, so there is one set of permission checks to review. A key is cut back to its maker's current role so that it is never more than the person behind it. Secrets go through the app and never through the model, because whatever an agent reads can end up in its transcript and its provider's logs.
