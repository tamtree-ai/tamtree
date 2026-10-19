# Connecting to AWS with an AWS role

Set up one AWS role connection that Cloud Function steps and Bedrock models use to reach your AWS account, so Tamtree never holds a long-lived key.

!!! info "Before you start"
    For people connecting Tamtree to their own AWS account. Adding a credential needs the editor [role](../../../get-started/key-ideas.md#member-and-role). You need the AWS command-line tool with a profile for the account your functions live in, or the account that should pay for Bedrock. New to AWS? Do steps 1 to 5 of [Your first AWS Lambda function, from zero](../../your-code/cloud-functions-start.md) first. About 5 minutes.

## What it is

An **AWS role** connection is a [credential](index.md) that holds a role ARN
and an External ID, and nothing secret. When something uses it, Tamtree
assumes the role with the External ID and calls AWS with the short-lived keys
AWS hands back:

```mermaid
flowchart LR
    T["Tamtree's AWS identity"] -- "AssumeRole<br/>+ External ID" --> R["Role in your account"]
    R --> L["Your Lambda functions"]
    R --> B["Bedrock models"]
```

The role trusts Tamtree **only together with this connection's External ID**.
That stops another Tamtree workspace from using your role even if it learns the
role's ARN. Tamtree generates the External ID, and nobody can edit it.

| Used by | What it does there | After setup, see |
|---|---|---|
| Cloud Function steps | Calls functions in your account | [Calling an AWS Lambda function with an AWS role](../../your-code/aws-role.md) |
| Bedrock models | Calls models in your account, billed to it | [Bedrock with an AWS role](../../models/bedrock-role.md) |

One connection can serve both. Everything using it signs in to AWS the same
way, so a change to the role reaches all of them.

## 1. Create the connection

Start from any of these places:

- **From Credentials.** Open **Credentials** → **New**, and choose **AWS role**.
- **From the model form.** On **Models** → **Add model**, choose *Bedrock (AWS)*,
  keep *Sign in to AWS with* on *AWS role (recommended)*, and click **Create new
  AWS role connection**. Tamtree keeps what you typed in the form, and brings
  you back to it once the connection is set up.
- **From a Cloud Function step.** Click **Create new** next to the step's
  **Connection** list.

Give the connection a name. Under **Region**, set **Default region** to the
region your functions run in, or the region your Bedrock model is called in,
for example `ap-southeast-2` or `us-east-1`. The setup commands use it too, so
set it now if you know it. It is optional, and you can change it later.

Then click **Save & continue setup**. That is all the form asks for. The Role
ARN has to wait: the role's trust policy needs the connection's External ID,
and the External ID only exists once the connection is saved. The form lists
the three steps that follow, and saving opens the first of them.

Until the role ARN is saved, **Credentials** lists the connection as *setup not
finished*. Its **Finish setting up** action, or a credential picker's **Finish
setup** link, brings you back to the step it is waiting on.

## 2. Create the role in your AWS account

The connection's page shows its setup as three numbered steps. In the first,
**1 · Create the role in AWS**, under *What the role is for*, choose:

| Choice | The role can |
|---|---|
| *Lambda functions* | Call the Lambda functions a Cloud Function step may call |
| *Bedrock models* | Call Bedrock models, and nothing else |
| *Storage (S3 buckets)* | Read, and optionally write, objects in buckets you name, for the S3 steps |
| *All* | All of the above, as one new role with its own stack. S3 access is added only if you name buckets. |

Coming from the model form, *Bedrock models* is already chosen. Tamtree saves
the choice with the connection as soon as you pick one, so the page shows the
same template, command and stack name when you come back to it. The step then
shows:

- the connection's **External ID**;
- **Tamtree's AWS principal**, the identity your role will trust;
- either a **Launch in AWS** button, or a **CLI command** with a **Download
  template** button. The button appears only when the operator has published
  the template (see [the last section](#for-whoever-runs-tamtree)).

With **Launch in AWS**, sign in to the account your functions live in, or the
account that should pay for Bedrock, check the stack's parameters and create
it.

With the **CLI command**, download the template, then run the command from the
folder you saved it in. Each choice has its own template, which holds that
choice's permissions and nothing else, so download it again if you change the
choice:

| Choice | Template |
|---|---|
| *Lambda functions* | `tamtree-lambda-role.yaml` |
| *Bedrock models* | `tamtree-bedrock-role.yaml` |
| *Storage (S3 buckets)* | `tamtree-storage-role.yaml` |
| *All* | `tamtree-all-role.yaml` |

The command ends with `--region` and `--profile`. The
region is the connection's **Default region**; if you left it empty, the command
says `<region>`. The profile is always `<profile>`. The page highlights each
`<…>` left in the command: write your own value in place of it, angle brackets
included, e.g. `--profile my-aws`. Drop `--profile` to use your default AWS
credentials. IAM roles are global, so
the region only decides where the stack lives.

=== "Lambda functions"

    ```sh
    aws cloudformation deploy --stack-name tamtree-functions-1a2b3c4d \
      --template-file tamtree-lambda-role.yaml --capabilities CAPABILITY_NAMED_IAM \
      --parameter-overrides TamtreePrincipalArn=<shown on the page> \
        ExternalId=<shown on the page> RoleName=tamtree-functions-1a2b3c4d \
      --region <region> --profile <profile>
    ```

=== "Bedrock models"

    ```sh
    aws cloudformation deploy --stack-name tamtree-bedrock-1a2b3c4d \
      --template-file tamtree-bedrock-role.yaml --capabilities CAPABILITY_NAMED_IAM \
      --parameter-overrides TamtreePrincipalArn=<shown on the page> \
        ExternalId=<shown on the page> RoleName=tamtree-bedrock-1a2b3c4d \
        'BedrockModels=*' \
      --region <region> --profile <profile>
    ```

=== "Storage (S3 buckets)"

    ```sh
    aws cloudformation deploy --stack-name tamtree-storage-1a2b3c4d \
      --template-file tamtree-storage-role.yaml --capabilities CAPABILITY_NAMED_IAM \
      --parameter-overrides TamtreePrincipalArn=<shown on the page> \
        ExternalId=<shown on the page> RoleName=tamtree-storage-1a2b3c4d \
        'BucketNames=<bucket names>' 'Access=read' \
      --region <region> --profile <profile>
    ```

    Replace `<bucket names>` with up to five bucket names, separated by commas
    with no spaces, such as `'BucketNames=renders,exports'`. If you list the
    buckets on the connection first (step 2's **S3 buckets** field), the
    command already has them. With **Launch in AWS**, type them into the
    stack's *BucketNames* parameter.

=== "All"

    ```sh
    aws cloudformation deploy --stack-name tamtree-functions-all-1a2b3c4d \
      --template-file tamtree-all-role.yaml --capabilities CAPABILITY_NAMED_IAM \
      --parameter-overrides TamtreePrincipalArn=<shown on the page> \
        ExternalId=<shown on the page> RoleName=tamtree-functions-all-1a2b3c4d \
        'BedrockModels=*' \
      --region <region> --profile <profile>
    ```

    As shown, the role can call your Lambda functions and Bedrock models, but
    has no S3 access. To add S3, list the buckets on the connection first
    (step 2's **S3 buckets** field): the command then also carries
    `'BucketNames=renders,exports' 'Access=read'`. You can also add those to
    the command yourself, or type them into **Launch in AWS**. The S3 settings
    are the same as for *Storage (S3 buckets)*.

Keep the quotes around `'BedrockModels=*'`, so your shell does not treat the
`*` as a file pattern.

!!! warning "Check which account you are deploying into"
    Without `--profile`, the AWS CLI uses your default profile. If that is a
    different account, the role is created there. Tamtree cannot reach your
    functions, and for Bedrock that account pays and may not have the model
    enabled. `aws sts get-caller-identity --profile <profile>` shows the
    account before you deploy.

The stack and the role share one name, which ends with the first eight
characters of the External ID:

| Choice | Stack and role |
|---|---|
| *Lambda functions* | `tamtree-functions-1a2b3c4d` |
| *Bedrock models* | `tamtree-bedrock-1a2b3c4d` |
| *Storage (S3 buckets)* | `tamtree-storage-1a2b3c4d` |
| *All* | `tamtree-functions-all-1a2b3c4d` |

Each connection gets its own, because each role trusts a different External
ID.

Each choice creates its own stack. If the connection already has a role and you
deploy another choice, the first role stays as it was. Paste the new role's ARN
in step 2, then delete the old stack in the CloudFormation console once nothing
uses it.

### What the role can do

The role can be assumed only by Tamtree's principal, and only with this
connection's External ID.

For *Lambda functions*, it can:

- list your Lambda functions;
- invoke, and read the configuration of, **functions whose names start with
  `tamtree-`**, and nothing else.

To let Tamtree call functions with another prefix, add
`FunctionNamePrefix=<prefix>` to `--parameter-overrides`. An empty prefix allows
every function in the account. A function outside the prefix still shows in the
step's list, because the role can list every function, but calling it fails
with an access-denied error.

For *Bedrock models*, it may:

| Permission | On | Used for |
|---|---|---|
| `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` | Inference profiles in your account, in every region | Chat and embedding models reached through a profile (`us.…`) |
| The same two | Foundation models, in every region | The model a profile routes to, in whichever region serves the call, and models called directly |
| `bedrock:Rerank` | `*` | A **rerank** model (Amazon or Cohere Rerank) |

It has no Marketplace permissions. Those are only needed the first time a
model is used in the account, which you do yourself in
[step 2 of the Bedrock start page](../../models/bedrock.md#2-enable-the-model-once).

To allow fewer models, change `'BedrockModels=*'` to a model ID prefix, for
example `'BedrockModels=anthropic.*'`. It narrows the foundation models the
role may call. Keep the region open: an inference profile may serve a call from
any region in its geography.

For *Storage (S3 buckets)*, the stack's parameters decide what the role can do:

| Parameter | Default | What it does |
|---|---|---|
| `BucketNames` | none, required | Up to five buckets, separated by commas with no spaces. |
| `KeyPrefix` | empty | Only keys that start with this, such as `jobs/`. Empty means every key. |
| `Access` | `read` | `read` lets S3 steps download and list. `read-write` lets the S3 **Put object** step upload too. |
| `KmsKeyArn` | empty | The customer-managed KMS key the buckets encrypt with, if any. |

| Permission | On | Used for |
|---|---|---|
| `s3:GetObject`, `s3:GetObjectVersion` | Keys under `KeyPrefix` in each bucket | The S3 **Get object** step |
| `s3:PutObject` | The same keys, only with `Access=read-write` | The S3 **Put object** step |
| `s3:ListBucket` | Each bucket, for names under `KeyPrefix` only | The S3 **List objects** step |
| `s3:GetBucketLocation` | Each bucket | The connection's **Test** |
| `kms:Decrypt`, `kms:GenerateDataKey` | `KmsKeyArn`, only when set | Encrypted buckets |

A key outside `KeyPrefix`, or a bucket that isn't listed, fails the step with
*S3 refused GetObject on s3://…: AccessDenied*. To change the buckets, the
prefix or the access, deploy the stack again with new values. The role keeps
its name and ARN.

## 3. Paste the role ARN and test

The page's step **2 · Connect the role** asks for the **Role ARN**, and opens with *Where
to find the Role ARN*:

- **Launched with the button:** in the CloudFormation console, open the stack,
  then its **Outputs** tab, and copy the value of `RoleArn`.
- **Deployed with the CLI:** the step shows a command that prints it, with the
  same `<region>` and `<profile>` placeholders. It names the stack of the
  choice selected in step 1, so with *Bedrock models* selected it says
  `tamtree-bedrock-…`:

    ```sh
    aws cloudformation describe-stacks --stack-name tamtree-functions-1a2b3c4d \
      --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" \
      --output text --region <region> --profile <profile>
    ```

- **A role you made yourself:** in the IAM console, open **Roles** and then the
  role. Its ARN is at the top of the summary. The role must trust Tamtree's
  principal with this connection's External ID, from the page's step 1.

For a storage role, also fill in **S3 buckets (storage roles only)** with the
buckets you passed as `BucketNames`, separated by commas. **Test** checks each
one. Leave it empty for any other kind of role.

Paste it into **Role ARN** and click **Save changes**. The page stays where it
is, and step 2 is marked *Done*. From then on the page shows what is saved: the
region as itself, and the Role ARN masked, as dots and its last four
characters. Type over either to replace it. Saving sends only what you changed,
so changing the region keeps the Role ARN.

In **3 · Test the connection**, click **Test connection**. A passing test names
the role session it reached:

> connected as arn:aws:sts::123456789012:assumed-role/tamtree-functions-1a2b3c4d/tamtree-connection-test — the role requires this connection's External ID <!-- docs-lint: quote -->

For a storage role, the result goes on to name the buckets it reached:
*…the role reaches renders, exports*.

Check that the account and role are the ones you meant. The test checks two
things: that Tamtree can assume the role **with** the External ID, and that the
role **refuses** Tamtree without it. It calls neither Lambda nor Bedrock; the
first call from a step, or the model's own **Test connection**, does that. If
it fails:

| The test says | What to do |
|---|---|
| *this AWS role connection has no role ARN yet…* | Paste the stack's `RoleArn` output into Role ARN and save, or create the role first ([section 2](#2-create-the-role-in-your-aws-account)). |
| *…lets Tamtree in without an External ID…* | The role's trust policy is missing the `sts:ExternalId` condition. Use the template, or add the condition. |
| *…not authorized to perform sts:AssumeRole…* | Check that the stack was deployed into the right account with this connection's External ID. On a self-host, also check Tamtree's own permission (see [the last section](#for-whoever-runs-tamtree)). |
| *this role is in Tamtree's own AWS account…* | Hosted Tamtree does not assume roles in its own account. Create the role in your account. |
| *…The role was refused by exports (AccessDenied)…* | Storage roles only. The bucket isn't in the stack's `BucketNames`, or its name is misspelled on the connection. Deploy the stack again with the bucket added, or fix the name. |
| *…list its buckets on the connection…* | Storage roles only. The role works, but the connection lists no buckets, so Test couldn't check them. Fill in **S3 buckets**. |

If you started from the model form, saving the role ARN takes you back to it,
with the connection chosen. Test the model there.

## What shows in CloudTrail

Tamtree reuses the short-lived keys it gets from the role, so CloudTrail in
your account shows an `AssumeRole` every so often, not one per call:

| Used by | Session name | How long the keys last |
|---|---|---|
| A Cloud Function run | `tamtree-<run id>` | Reused until most of their hour is used; one `AssumeRole` per role and region every so often |
| Bedrock models | `tamtree-models` | 15 minutes. Tamtree gets new ones before they expire, about one `AssumeRole` every 12 minutes for each region while models are in use, so a long agent run or a large knowledge base import keeps working. |
| **Test** on the connection or a model | `tamtree-connection-test` | One call |

## Removing access

Delete the stack, or just the role. Use the stack name from your command:

```sh
aws cloudformation delete-stack --stack-name tamtree-functions-1a2b3c4d \
  --region <region> --profile <profile>
```

Every step and model using the connection stops working. No keys exist to
rotate or leak. Keys Tamtree already holds stay valid until they expire: at
most an hour for Cloud Function runs, at most 15 minutes for Bedrock. To cut
those off at once too, use **Revoke active sessions** on the role in the IAM
console before deleting it.

Deleting the connection in Tamtree unlinks every model that uses it, and each
of them then says it has no AWS access key or AWS role until you choose another
connection.

## For whoever runs Tamtree

On a self-hosted Tamtree, role connections only work once the operator has given Tamtree an AWS identity of its own, allowed to assume `tamtree-functions-*`, `tamtree-bedrock-*` and `tamtree-storage-*` roles. [Cloud Functions: setting up Tamtree's AWS identity](../../../self-hosting/advanced/cloud-functions-setup.md) shows how. If you use hosted Tamtree, its operator has done this.

## Next

<div class="grid cards" markdown>

- **Use it in a Cloud Function step**

    Pick the connection in a step and call your function.

    [Calling an AWS Lambda function with an AWS role](../../your-code/aws-role.md#2-use-it-in-a-step)

- **Use it for a Bedrock model**

    Add a model that signs in with the connection, and test it.

    [Bedrock with an AWS role](../../models/bedrock-role.md#2-add-the-model-in-tamtree)

- **Use it in an S3 step**

    In an S3 **Get object**, **Put object** or **List objects** step, pick a storage role
    connection instead of AWS S3 keys. Leave *Region* empty to use the
    connection's default region.

    [Storage roles](#what-the-role-can-do)

</div>
