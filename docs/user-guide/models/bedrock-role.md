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

The role trusts Tamtree **only together with this connection's External ID**.
That stops another Tamtree workspace from using your role even if it learns the
role's ARN. Tamtree generates the External ID, and nobody can edit it.

One connection serves every model that chooses it, and the same connection can
also serve [Cloud Function steps](../your-code/aws-role.md). Everything using it
signs in to AWS the same way, so a change to the role reaches all of them.

## 1. Create the connection

Start from either place:

- **From the model form.** On **Models** → **Add model**, choose *Bedrock (AWS)*,
  keep *Sign in to AWS with* on *AWS role (recommended)*, and click **Create new
  AWS role connection**. Tamtree keeps what you typed in the form, and brings
  you back to it when the connection is saved with its role ARN.
- **From Credentials.** Open **Credentials** → **New**, and choose **AWS role**.

Then give the connection a name and set **Default region** to the region from
[step 1 of the start page](bedrock.md#1-choose-the-model-id-and-region), for
example `us-east-1`. Leave **Role ARN** empty and **Save**.

Role ARN is optional at this point because the role does not exist yet: its
trust policy needs the External ID, and the External ID only exists once the
connection is saved. Saving takes you to the connection's edit page.

## 2. Create the role in your AWS account

The edit page has a section called **Set up the role in AWS**. Under *What the
role is for*, choose:

| Choice | The role can |
|---|---|
| *Bedrock models* | Call Bedrock models, and nothing else |
| *Both* | Call Bedrock models, and the Lambda functions a [Cloud Function step](../your-code/aws-role.md) may call. If this connection already has its Lambda stack, deploying this updates it in place. |

Coming from the model form, *Bedrock models* is already chosen. The section
then shows the connection's **External ID**, **Tamtree's AWS principal** (the
identity your role will trust), and either a **Launch in AWS** button or a
**CLI command** with a **Download template** button.

With **Launch in AWS**, sign in to the account that should pay, check the
stack's parameters and create it.

With the **CLI command**, download the template, then run the command from the
folder you saved it in. **Add `--profile` and `--region`** for the account that
should pay. Write your own values in place of each `<…>`, angle brackets
included. For *Bedrock models* the command looks like this:

```sh
aws cloudformation deploy --profile <your-profile> --region <your-region> \
  --stack-name tamtree-bedrock-1a2b3c4d \
  --template-file tamtree-lambda-role.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides TamtreePrincipalArn=<shown on the page> \
    ExternalId=<shown on the page> RoleName=tamtree-bedrock-1a2b3c4d \
    'BedrockModels=*' LambdaFunctions=false
```

Keep the quotes around `'BedrockModels=*'`, so your shell does not treat the
`*` as a file pattern.

!!! warning "Check which account you are deploying into"
    Without `--profile`, the AWS CLI uses your default profile. If that is a
    different account, the role is created there, that account pays, and it
    may not have the model enabled. `aws sts get-caller-identity --profile
    <your-profile>` shows the account before you deploy.

For *Bedrock models*, the stack and the role are both named `tamtree-bedrock-`
plus the first eight characters of the External ID. For *Both*, they are named
`tamtree-functions-…`, the same as a Lambda-only role.

### What the role can do

The role can be assumed only by Tamtree's principal, and only with this
connection's External ID. For Bedrock it may:

| Permission | On | Used for |
|---|---|---|
| `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` | Inference profiles in your account, in every region | Chat and embedding models reached through a profile (`us.…`) |
| The same two | Foundation models, in every region | The model a profile routes to, in whichever region serves the call, and models called directly |
| `bedrock:Rerank` | `*` | A **rerank** model (Amazon or Cohere Rerank) |

It has no Marketplace permissions. Those are only needed the first time a
model is used in the account, which you did yourself in
[step 2 of the start page](bedrock.md#2-enable-the-model-once).

To allow fewer models, change `'BedrockModels=*'` to a model ID prefix, for
example `'BedrockModels=anthropic.*'`. It narrows the foundation models the
role may call. Keep the region open: an inference profile may serve a call from
any region in its geography.

## 3. Paste the role ARN and test

When the stack is created, read its `RoleArn` output:

```sh
aws cloudformation describe-stacks --profile <your-profile> --region <your-region> \
  --stack-name tamtree-bedrock-1a2b3c4d \
  --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" --output text
```

Paste it into **Role ARN** on the connection's edit page, **Save**, then click
**Test**. A passing test names the role session it reached:

> connected as arn:aws:sts::123456789012:assumed-role/tamtree-bedrock-1a2b3c4d/tamtree-connection-test — the role requires this connection's External ID <!-- docs-lint: quote -->

Check that the account and role are the ones you meant. This test checks that
Tamtree can assume the role with the External ID, and that the role refuses
Tamtree without it. It does not call Bedrock; the model's own test in step 5
does. If it fails, the table in
[Connecting with an AWS role](../your-code/aws-role.md#3-paste-the-role-arn-and-test)
says what each message means.

If you started from the model form, saving takes you back to it, with the
connection chosen.

## 4. Add the model in Tamtree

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

## 5. Test the connection

On the model's page, click **Test connection**. Tamtree assumes the role, then
sends Bedrock one tiny real request (a few tokens, billed to your account).
Tamtree shows your AWS account number as `[account]`.

| What you see | What to do |
|---|---|
| *Bedrock: Tamtree could not assume arn:aws:iam::[account]:role/… It needs a trust policy …* | The role does not trust Tamtree with this connection's External ID. Check that the stack was deployed with the External ID shown on the connection's page. On a self-host, also check that Tamtree's own AWS identity may assume `tamtree-bedrock-*` roles (see [the last section](#for-whoever-runs-tamtree)). |
| *Bedrock: the AWS role connection cannot be used: this Tamtree has no AWS identity to assume … from …* | The server has no AWS identity of its own. See [the last section](#for-whoever-runs-tamtree). |
| *… this role is in Tamtree's own AWS account …* | Hosted Tamtree does not assume roles in its own account. Create the role in your account. |
| *… is not authorized to perform: bedrock:InvokeModel …* | The role does not allow this model. It was made for Lambda functions only, or `BedrockModels` leaves the model out. Deploy the stack again with *Bedrock models* or *Both* (step 2). |
| *You don't have access to the model with the specified model ID* | The account has not been given the model yet. Do [step 2 of the start page](bedrock.md#2-enable-the-model-once). |
| *… has no AWS access key or AWS role …* | The model's connection was deleted. Choose another AWS role connection and save. |

When a test fails because of the role, the model's page links to the
connection, where you can fix it.

## 6. Use it

Make it the workspace default, pin it on an agent, or add it to a
model collection so it can fail over to another model. These work the same
for every provider. See [Use the model](add-a-model.md#3-use-the-model).

The keys Tamtree gets from the role last 15 minutes, and Tamtree gets new ones
before they expire, so a long agent run or a large knowledge base import keeps
working. CloudTrail in your account shows `AssumeRole` calls with the session
name `tamtree-models`, about one every 12 minutes for each region while models
are in use, not one per call. Test calls show as `tamtree-connection-test`.

## Removing access

Delete the stack, or just the role:

```sh
aws cloudformation delete-stack --profile <your-profile> --region <your-region> \
  --stack-name tamtree-bedrock-1a2b3c4d
```

Every model on the connection stops working. No keys exist to rotate or leak.
Keys Tamtree already holds stay valid until they expire, at most 15 minutes. To
cut those off at once too, use **Revoke active sessions** on the role in the
IAM console before deleting it.

Deleting a model leaves its connection in place. Deleting the connection
unlinks every model that uses it, and each of them then says it has no AWS
access key or AWS role until you choose another connection.

## For whoever runs Tamtree

On a self-hosted Tamtree, role connections only work once the operator has given Tamtree an AWS identity of its own, allowed to assume `tamtree-bedrock-*` and `tamtree-functions-*` roles. [Cloud Functions: setting up Tamtree's AWS identity](../../self-hosting/advanced/cloud-functions-setup.md) shows how. If you use hosted Tamtree, its operator has done this.

## Next

- [Adding and using a model](add-a-model.md) covers the workspace default, agents and model collections.
- [Bedrock with access keys](bedrock-access-keys.md) is the other way to sign in.
