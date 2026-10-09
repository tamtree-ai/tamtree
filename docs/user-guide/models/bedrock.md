# Using a model on AWS Bedrock

Use a model such as Claude or Llama through your own AWS account, so AWS bills that account for every call.

!!! info "Before you start"
    For people who want agents and workflows to use a model through their own AWS account. You need the AWS command-line tool, with a profile for the account that should pay. New to AWS? [Your first AWS Lambda function, from zero](../your-code/cloud-functions-start.md) steps 1 to 5 set that up. Takes about 10 minutes, then the page for the way you sign in.

## What it is

Bedrock runs Claude, Llama, Titan and other models inside your AWS account, billed to that account. To use one from Tamtree, you add a [model profile](../../get-started/key-ideas.md#model-profile) with the provider *Bedrock (AWS)*, and choose how Tamtree signs in to your account:

| Sign in with | What Tamtree stores | When to use it |
|---|---|---|
| **AWS role** (recommended) | Nothing secret: a connection with a role ARN and an External ID | Tamtree assumes a role in your account and calls with keys that expire within 15 minutes. One role serves every model, and you revoke it by deleting the role. See [Bedrock with an AWS role](bedrock-role.md). |
| **Access keys** | An IAM user's access key and secret, on the model profile | Quick to try, but they are long-lived keys, and each model stores its own copy. See [Bedrock with access keys](bedrock-access-keys.md). |

```mermaid
flowchart LR
    T["Tamtree"] -- "an AWS role<br/>or your access key" --> B["Bedrock<br/>in your AWS account"] --> M["The model"]
```

Both ways start with the same two steps on this page.

## 1. Choose the model ID and region

Bedrock calls go to one region. Most current models, Claude among them,
are reached through a cross-region inference profile: an ID with a
geography prefix (`us.`, `eu.`, `apac.`, `au.`, `global.`) that lets Bedrock
serve the call from any region in that geography. Use the inference profile's
ID, not the bare model ID:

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
`us-west-2`, an `eu.` profile from an EU region such as `eu-central-1`.

Write down both. You need them when you add the model.

## 2. Enable the model once

In the AWS console, open *Amazon Bedrock* in the region from step 1 and find
the model in the *Model catalog*. Open it in the playground and send it one
message. For an Anthropic model, Bedrock first asks for use-case details: submit
the form and wait until the model answers. Anthropic asks for this once per
account.

Do this as yourself, in the console. Some models are sold through AWS
Marketplace, and the first use subscribes the account. After that, Tamtree's
role or IAM user needs only permission to call the model, and no Marketplace
permissions.

## 3. Choose how Tamtree signs in

<div class="grid cards" markdown>

- **AWS role** (recommended)

    No key stored. One [credential](../workspace/credentials/index.md) serves every model, and Cloud Function steps too.

    Set it up: [Connecting to AWS with an AWS role](../workspace/credentials/aws-role.md)

    Add the model: [Bedrock with an AWS role](bedrock-role.md)

- **Access keys**

    An IAM user's key, saved on the model profile. Quick to try; each model stores its own copy.

    [Bedrock with access keys](bedrock-access-keys.md)

</div>

## Why Tamtree never calls Bedrock as itself

The machine Tamtree runs on may have AWS credentials of its own, for its file
storage, or to assume the roles its users create. Tamtree never calls Bedrock
with them. If it did, a model with no key or role would run on whoever operates
the server, on their bill, and the error it got back would name their AWS user.
A Bedrock model calls with the role or the key it is set up with, or not at all.

## Next

- [Adding and using a model](add-a-model.md) covers the workspace default, agents and model collections.
- [Model prices](model-prices.md) explains the costs Tamtree shows for Bedrock calls.
