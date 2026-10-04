# Using a model on AWS Bedrock

Use a model such as Claude or Llama through your own AWS account, so AWS bills that account for every call.

!!! info "Before you start"
    For people who want agents and workflows to use a model through their own AWS account. You need the AWS command-line tool, with a profile for the account that should pay, allowed to create IAM users. New to AWS? [Your first AWS Lambda function, from zero](../your-code/cloud-functions-start.md) steps 1 to 5 set that up. Takes about 15 minutes the first time.

## What it is

Bedrock runs Claude, Llama, Titan and other models inside your AWS account, billed to that account. To use one from Tamtree, you create an IAM user that may call Bedrock, and save its access key on a [model profile](../../get-started/key-ideas.md#model-profile). Tamtree then calls Bedrock with that key, and only that key.

```mermaid
flowchart LR
    T["Tamtree"] -- "your access key<br/>and secret" --> B["Bedrock<br/>in your AWS account"] --> M["The model"]
```

| | |
|---|---|
| What you give Tamtree | An IAM user's access key and secret, the model ID, and a region |
| What Tamtree stores | The key and secret, encrypted, on this model profile only |
| Setup on Tamtree's side | None. Tamtree never uses an AWS identity of its own for Bedrock. |
| Revoking access | Deactivate or delete the key |

The six steps take about fifteen minutes the first time.

## 1. Choose the model ID and region

Bedrock calls go to one region. Most current models, Claude among them,
are reached through a cross-region inference profile: an ID with a
geography prefix (`us.`, `eu.`, `apac.`, `global.`) that lets Bedrock serve the
call from any region in that geography. Use the inference profile's ID, not the
bare model ID:

| Use | Example ID |
|---|---|
| Chat, through an inference profile | `us.anthropic.claude-haiku-4-5-20251001-v1:0` |
| Embeddings (called directly in a region) | `amazon.titan-embed-text-v2:0` |

To list the inference profiles in a region, with their exact IDs:

```sh
aws bedrock list-inference-profiles --profile <your-profile> --region us-east-1 \
  --query 'inferenceProfileSummaries[].inferenceProfileId' --output table
```

Then pick the region Tamtree will call. It has to be one the profile
starts from: a `us.` profile from a US region such as `us-east-1` or
`us-west-2`, an `eu.` profile from an EU region such as `eu-central-1`. Left
blank in Tamtree, the region is `us-east-1`.

Write down both. You need them in steps 3 and 4.

## 2. Make sure the account may use the model

In the AWS console, open *Amazon Bedrock* in the region from step 1 and find
the model in the *Model catalog*. If Bedrock asks you to request access or to
submit use-case details first, do that and wait until the model shows as
available. Anthropic models ask for this once per account.

## 3. Create an IAM user for Tamtree

Give Tamtree a user of its own. Never use your own keys or the account's root
keys. This policy lets it call models and nothing else.

Write your own value in place of `<your-profile>`, angle brackets included,
for example `my-aws`. Run the commands one block at a time, from any folder:

```sh
ACCOUNT=$(aws sts get-caller-identity --profile <your-profile> --query Account --output text)

cat > tamtree-bedrock-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow",
      "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      "Resource": [
        "arn:aws:bedrock:*:${ACCOUNT}:inference-profile/*",
        "arn:aws:bedrock:*::foundation-model/*"
      ] },
    { "Effect": "Allow",
      "Action": "bedrock:Rerank",
      "Resource": "*" }
  ]
}
EOF

aws iam create-user --profile <your-profile> --user-name tamtree-bedrock
aws iam put-user-policy --profile <your-profile> --user-name tamtree-bedrock \
  --policy-name tamtree-bedrock --policy-document file://tamtree-bedrock-policy.json
aws iam create-access-key --profile <your-profile> --user-name tamtree-bedrock
```

The last command prints an `AccessKeyId` and a `SecretAccessKey`. Copy both now:
AWS never shows the secret again.

What the policy is for:

| Part | Used for | Without it |
|---|---|---|
| `bedrock:InvokeModel` | Every call, including **Test connection** | Every call fails with *not authorized to perform: bedrock:InvokeModel* |
| `bedrock:InvokeModelWithResponseStream` | Replies that stream in as they are written | Streaming replies fail; the test can still pass |
| `bedrock:Rerank` | A **rerank** model (Amazon or Cohere Rerank) | Reranking fails with *not authorized to perform: bedrock:Rerank* |
| `inference-profile/*` | Calling a model through an inference profile (`us.…`) | Calls through a profile are refused |
| `foundation-model/*`, every region (`*`) | The model the profile routes to, in whichever region serves the call | Calls fail some of the time, depending on which region served them |

To allow fewer models, narrow the two `Resource` lines, for example
`inference-profile/us.anthropic.*` and `foundation-model/anthropic.*`. Keep the
region as `*` in the `foundation-model` line: an inference profile may serve a
call from any region in its geography.

!!! warning "Check which account you are creating the user in"
    Without `--profile`, the AWS CLI uses your default profile. If that is a
    different account, that account pays, and it may not have the model
    enabled. `aws sts get-caller-identity --profile <your-profile>` shows the
    account first.

## 4. Add the model in Tamtree

1. Open **Models** and click **Add model**.
2. *Name*: for example *Claude Haiku (Bedrock)*.
3. *Provider*: *Bedrock (AWS)*.
4. *Model*: the ID from step 1, for example
   `us.anthropic.claude-haiku-4-5-20251001-v1:0`.
5. *What is this model for?*: *Chat* for a Claude or Llama model,
   *Embeddings* for a Titan or Cohere embedding model.
6. *AWS access key ID* and *AWS secret access key*: the two values from
   step 3. Both are required. **Add model** stays disabled until both are filled
   in.
7. *AWS session token*: leave it empty. It is only for temporary keys, which
   expire and would stop the model working.
8. *AWS region*: the region from step 1, for example `us-east-1`. Left blank, it is
   `us-east-1`.
9. Click **Add model**. You land on the model's page.

Each Bedrock model stores its own copy of the key. If you add several, each
needs the key pasted in. The *AWS access keys* connections on the
**Credentials** page are for Cloud Function steps; a Bedrock model does not use
them.

## 5. Test the connection

Click **Test connection**. Tamtree sends Bedrock one tiny real request (a few
tokens, billed to your account) and shows the result in the **Connection**
card:

- Passed: *Reached: Yes* and the *Round trip* time. An embeddings
  model also shows its *Dimensions*.
- Failed: Bedrock's own message. Tamtree shows your AWS account number as
  `[account]`.

| What you see | What to do |
|---|---|
| *… has no AWS access key* | The model has no key saved. Paste both halves (step 4) and save. |
| *… is not authorized to perform: bedrock:InvokeModel on resource: …inference-profile/…* | The policy does not cover inference profiles. Check the first `Resource` line (step 3). |
| *… is not authorized to perform: bedrock:InvokeModel on resource: …foundation-model/…* | The policy does not cover the model in the region that served the call. Use `*` for the region in the second `Resource` line (step 3). |
| *The security token included in the request is invalid* | The access key ID is wrong, or the key was deleted or deactivated. Paste it again, or create a new key. |
| *The request signature we calculated does not match …* | The secret is wrong. Paste it again; if it is lost, create a new key. |
| *Invocation of model ID … with on-demand throughput isn't supported* | The model is only reached through an inference profile. Use the `us.…` / `eu.…` ID (step 1). |
| *The provided model identifier is invalid* | A typo in *Model*, or the model is not offered in that region. Check step 1. |
| *You don't have access to the model with the specified model ID* | The account has not been given the model yet. Do step 2. |

If you fix a field and test again, Tamtree saves it first, so the test always
uses what the page shows.

## 6. Use it

Make it the workspace default, pin it on an agent, or add it to a
model collection so it can fail over to another model. These work the same
for every provider. See [Use the model](add-a-model.md#3-use-the-model).

## Rotating and removing access

To rotate the key, create a second one for the user:

```sh
aws iam create-access-key --profile <your-profile> --user-name tamtree-bedrock
```

On the model's page, paste the new key ID and secret, click **Save changes**,
then **Test connection**. Once it passes, delete the old key:

```sh
aws iam delete-access-key --profile <your-profile> --user-name tamtree-bedrock \
  --access-key-id <old key id>
```

If several models share the key, update each one before you delete the old key.

To stop Tamtree calling Bedrock at once, deactivate the key. Every call from
every model using it fails until it has a new one:

```sh
aws iam update-access-key --profile <your-profile> --user-name tamtree-bedrock \
  --access-key-id <key id> --status Inactive
```

## Why Tamtree never uses its own AWS identity

The machine Tamtree runs on may have AWS credentials of its own, for its file
storage or for calling Cloud Functions. Tamtree never uses them for Bedrock. If
it did, a model with no key would run on whoever operates the server, on their
bill, and the error it got back would name their AWS user. A Bedrock model
calls with the key saved on it or not at all, and a blank region means
`us-east-1`, never the server's region.

## Next

- [Adding and using a model](add-a-model.md) covers the workspace default, agents and model collections.
- [Model prices](model-prices.md) explains the costs Tamtree shows for Bedrock calls.
