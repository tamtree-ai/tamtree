# Bedrock with an AWS role

Let Bedrock models call your AWS account through a role, so Tamtree never holds a long-lived key.

!!! info "Before you start"
    For people who want agents and workflows to use Bedrock models in their own AWS account. Do steps 1 and 2 of [Using a model on AWS Bedrock](bedrock.md) first. You need the AWS command-line tool with a profile for that account. About 10 minutes.

## What it is

An **AWS role** connection holds a role ARN and an External ID, and nothing
secret. When a model calls Bedrock, Tamtree assumes the role with the External
ID and calls with the short-lived keys AWS hands back:

```mermaid
flowchart LR
    T["Tamtree's AWS identity"] -- "AssumeRole<br/>+ External ID" --> R["Role in your account"] --> B["Bedrock"] --> M["The model"]
```

One connection serves every model that chooses it, and the same connection can
also serve [Cloud Function steps](../your-code/aws-role.md).

## 1. Set up the connection

Follow [Connecting to AWS with an AWS role](../workspace/credentials/aws-role.md)
up to and including **Test**.

The quickest way in is the model form: on **Models** → **Add model**, choose
*Bedrock (AWS)*, keep *Sign in to AWS with* on *AWS role (recommended)*, and
click **Create new AWS role connection**. Tamtree keeps what you typed, and
brings you back to the form, with the connection chosen, once it is saved with
its role ARN.

Under *What the role is for*, keep *Bedrock models*, which the model form
chooses for you, or choose *All* if Cloud Function steps or S3 steps should
use this connection too.

Set the connection's **Default region** to the region from
[step 1 of the start page](bedrock.md#1-choose-the-model-id-and-region), for
example `us-east-1`. The connection's **Test** does not call Bedrock; the
model's own test in step 3 does.

## 2. Add the model in Tamtree

1. Open **Models** and click **Add model**, or carry on in the form you came
   back to.
2. *Name*: for example *Claude Haiku (Bedrock)*.
3. *Provider*: *Bedrock (AWS)*.
4. *Model*: the ID from
   [step 1 of the start page](bedrock.md#1-choose-the-model-id-and-region), for
   example `us.anthropic.claude-haiku-4-5-20251001-v1:0`.
5. *What is this model for?*: *Chat* for a Claude or Llama model,
   *Embeddings* for a Titan or Cohere embedding model.
6. *Sign in to AWS with*: *AWS role (recommended)*.
7. *AWS role connection*: the connection from step 1.
8. *AWS region (optional)*: leave it blank to use the connection's Default
   region. Fill it in only when this model should call a different region. With
   neither set, it is `us-east-1`.
9. Click **Add model**. You land on the model's page, where the rail shows
   *Signs in with* and the connection's name.

Add as many models as you like on the same connection. None of them stores a
key.

## 3. Test the connection

On the model's page, click **Test connection**. Tamtree assumes the role, then
sends Bedrock one tiny real request (a few tokens, billed to your account).
Tamtree shows your AWS account number as `[account]`.

| What you see | What to do |
|---|---|
| *Bedrock: Tamtree could not assume arn:aws:iam::[account]:role/… It needs a trust policy …* | The role does not trust Tamtree with this connection's External ID. Check that the stack was deployed with the External ID shown on the connection's page. On a self-host, also check that Tamtree's own AWS identity may assume `tamtree-bedrock-*` roles (see [the last section](#for-whoever-runs-tamtree)). |
| *Bedrock: the AWS role connection cannot be used: this Tamtree has no AWS identity to assume … from …* | The server has no AWS identity of its own. See [the last section](#for-whoever-runs-tamtree). |
| *… this role is in Tamtree's own AWS account …* | Hosted Tamtree does not assume roles in its own account. Create the role in your account. |
| *… is not authorized to perform: bedrock:InvokeModel …* | The role does not allow this model. It was made for Lambda functions only, or `BedrockModels` leaves the model out. Deploy the stack again with *Bedrock models* or *All* ([how](../workspace/credentials/aws-role.md#2-create-the-role-in-your-aws-account)). |
| *You don't have access to the model with the specified model ID* | The account has not been given the model yet. Do [step 2 of the start page](bedrock.md#2-enable-the-model-once). |
| *… has no AWS access key or AWS role …* | The model's connection was deleted. Choose another AWS role connection and save. |

When a test fails because of the role, the model's page links to the
connection, where you can fix it.

## 4. Use it

Make it the workspace default, pin it on an agent, or add it to a
model collection so it can fail over to another model. These work the same
for every provider. See [Use the model](add-a-model.md#3-use-the-model).

The keys Tamtree gets from the role last 15 minutes, and Tamtree gets new ones
before they expire, so a long agent run or a large knowledge base import keeps
working. CloudTrail in your account shows `AssumeRole` calls with the session
name `tamtree-models`, about one every 12 minutes for each region while models
are in use, not one per call.

## Removing access

Delete the stack, or just the role, and every model on the connection stops
working. [Removing access](../workspace/credentials/aws-role.md#removing-access)
has the command, and how to cut off keys Tamtree already holds.

Deleting a model leaves its connection in place. Deleting the connection
unlinks every model that uses it, and each of them then says it has no AWS
access key or AWS role until you choose another connection.

## For whoever runs Tamtree

On a self-hosted Tamtree, role connections only work once the operator has given Tamtree an AWS identity of its own, allowed to assume `tamtree-bedrock-*` and `tamtree-functions-*` roles. [Cloud Functions: setting up Tamtree's AWS identity](../../self-hosting/advanced/cloud-functions-setup.md) shows how. If you use hosted Tamtree, its operator has done this.

## Next

- [Adding and using a model](add-a-model.md) covers the workspace default, agents and model collections.
- [Bedrock with access keys](bedrock-access-keys.md) is the other way to sign in.
