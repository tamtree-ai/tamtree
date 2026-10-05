# Adding and using a model

Connect an AI model, such as Claude or GPT, to your workspace, test it, and choose where it is used.

!!! info "Before you start"
    For people setting up the AI a workspace uses. Adding a model needs the admin [role](../../get-started/key-ideas.md#member-and-role). You need an account with the provider you want to use, and an API key from it. Takes about 10 minutes.

## What it is

Every agent, AI step, judge and knowledge base in Tamtree calls a model through a [model profile](../../get-started/key-ideas.md#model-profile). A profile says which provider to call, which model to ask for, the key that lets you in, and what the model is for. Profiles live on **Connect → Models**.

```mermaid
flowchart LR
    A["Agent, AI step,<br/>knowledge base"] --> P["Model profile<br/>provider · model · key"]
    P --> V["Provider<br/>Anthropic, OpenAI, OpenRouter,<br/>AWS Bedrock, Ollama"]
    V -- "bills" --> Y["Your account<br/>with the provider"]
```

Your workspace pays the provider directly. Tamtree calls a model only with the
key you saved on its profile, never with a key or cloud account of its own (see
[Your keys, never the server's](#your-keys-never-the-servers)).

## Pick a provider

| Provider | What you give Tamtree | Model ID looks like |
|---|---|---|
| Anthropic | An API key from the Anthropic Console | `claude-haiku-4-5` |
| OpenAI | An API key from the OpenAI platform | `gpt-5-mini` |
| OpenRouter | An OpenRouter key: one key, many vendors' models | `anthropic/claude-sonnet-4.5` |
| Bedrock (AWS) | An IAM user's access key and secret, in your AWS account | `us.anthropic.claude-haiku-4-5-20251001-v1:0` |
| Ollama (local) | The address of an Ollama server Tamtree can reach; no key | `llama3.2` |

Bedrock takes the most setup, so it has its own step-by-step page:
[Using a model on AWS Bedrock](bedrock.md). The steps below cover every
provider.

## 1. Add the model

1. Open **Models** and click **Add model**.
2. *Name*: what you will pick it by, in plain language, e.g. *Fast drafts* or
   *Claude for support replies*. Names are unique in a workspace.
3. *Provider*: pick one from the table above.
4. *Model*: the provider's exact model ID, copied from the provider. A typo
   is only caught when the model is called, so copy it rather than retyping it.
   - For OpenRouter, use the `vendor/model` ID exactly as
     [openrouter.ai/models](https://openrouter.ai/models) lists it. The
     `vendor/` part is the part people leave off.
5. *What is this model for?*
   - *Chat* writes and reasons: agents, workflows, judges. Pick this unless
     you know you need one of the other two.
   - *Embeddings* turns text into vectors so knowledge bases can be searched.
   - *Re-ranking* reorders search results by how well they answer the
     question.
6. *Collections* (optional): add the model to one or more
   [model collections](#use-a-collection-to-fail-over). You can do this later.
7. The credential, which depends on the provider:
   - Anthropic, OpenAI, OpenRouter: paste the *API key*.
   - Ollama: set *Server address* to the Ollama server, e.g.
     `http://ollama.internal:11434`. Tamtree's server makes the call, so the
     address has to be reachable from there. `localhost` means Tamtree's own
     machine, not yours.
   - Bedrock: follow [the Bedrock page](bedrock.md).
8. Click **Add model**. It stays disabled until the required fields are
   filled in. You land on the model's page.

The key is stored encrypted and never shown again. The model's page only says
whether one is saved (*Key saved* or *No key*).

## 2. Test the connection

On the model's page, click **Test connection**. Tamtree makes one tiny real
call with the saved settings: a one-word chat message, or one embedding for an
embeddings model. The **Connection** card shows the result.

- Passed: *Reached: Yes* and the *Round trip* time. An embeddings model
  also shows its *Dimensions*, the vector width a knowledge base built with it
  will have.
- Failed: the provider's own message, in red.

| What you see | What to do |
|---|---|
| An invalid or incorrect API key | Paste the key again, or create a new one with the provider. |
| A model that is not found or does not exist | Check the *Model* ID against the provider's list. It is case-sensitive. |
| *… has no AWS access key or AWS role* | A Bedrock model needs an AWS role connection or its own key pair. If it had a connection, the connection was deleted. See [the Bedrock page](bedrock.md). |
| Connection refused, or the server cannot be reached (Ollama) | The *Server address* is wrong or not reachable from Tamtree's server. |
| Rate limited, or quota or credit exhausted | The provider account is out of credit or at its limit. Fix it with the provider. |

If you change any field, Test connection saves it first, so it never tests the
settings you just replaced.

## 3. Use the model

A model does nothing until something picks it. There are three ways, from
broadest to most specific.

### Make it the workspace default

On the model's page, turn on **Use *name* by default**. The default is what
everything that has not been given a model of its own uses. Exactly one model
holds it, so turning it on takes it away from the current default. Only a
*Chat* model can be the default.

### Pin it on an agent

Open the agent, go to its **Model** section and pick the model. The agent then
always uses it. Leaving the field blank means *Workspace default*. To add a
model without leaving the agent, choose **＋ New model profile…** in the same
list.

### Use a collection to fail over

A model collection (**Connect → Model collections**) is an ordered list of
models. Pick a collection instead of a single model, and Tamtree tries the
collection's models in order:

- The first model is the collection's default. You set the order on the
  collection's page, not on the model's.
- *Chat* collections fail over: if a model errors, the next one is tried.
- *Embeddings* and *Re-ranking* collections use only their first model.
  Switching embedding models midway would produce vectors a knowledge base
  cannot compare.

Every workspace starts with two collections you cannot delete: *Composer*,
the model that builds workflows from a description, and *Embedding*, the
model knowledge bases embed with when nothing else is chosen.

## Changing or removing a key

On the model's page, credential fields left blank keep the saved key. To
replace it, paste the new key and click **Save changes**, then **Test
connection**. Revoke the old key with the provider only once the test passes.

To remove the model, open **⋯** → **Remove model**. Agents pinned to it fall
back to the workspace default.

## Your keys, never the server's

A model profile is the whole configuration. Nothing it leaves blank is filled
in from the server Tamtree runs on:

- No server keys. A profile with no key is not quietly given one. Its calls
  fail and name the missing key. Tamtree's server ignores provider keys in its
  own environment (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and the like).
- No server cloud account. A Bedrock model always calls AWS with the access
  key saved on it, never with the AWS identity of the machine Tamtree runs on.
- No server defaults. A blank Bedrock region means `us-east-1` on every
  install, never the region the server happens to run in.

So what a model costs, and whose account it runs in, is always the workspace's
own choice, and the same on every Tamtree.

## Next

- [Using a model on AWS Bedrock](bedrock.md) walks through the AWS setup.
- [Model prices](model-prices.md) explains the costs Tamtree shows.
- [Agents](../agents-and-ai/agents.md) shows how to pick a model for an agent.
