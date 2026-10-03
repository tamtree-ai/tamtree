# Calling an AWS Lambda function with an AWS role

*For: everyone building flows that call code in their own AWS account; the last
section is for whoever runs a self-hosted Tamtree · Assumes: the AWS CLI with a
profile for the account your functions live in. New to AWS? Do steps 1–5 of
[Your first AWS Lambda function, from zero](cloud-functions-start.md) first.*

A **Cloud Function** step calls a function in your own cloud account and turns
its reply into items. On AWS Lambda it needs a **connection**, which can be one
of two kinds:

| Connection | What Tamtree stores | When to use it |
|---|---|---|
| **AWS role** | Nothing secret: a role ARN and an External ID | The recommended setup. Tamtree assumes a role in your account; you can revoke it by deleting the role. |
| **AWS access keys** | An access key and secret | Quick to try, but they are long-lived keys. See [Calling an AWS Lambda function with AWS access keys](cloud-functions-access-keys.md). |

This page walks through the AWS role connection. It takes about five minutes.

```
Tamtree's AWS identity ──AssumeRole + External ID──▶ role in your account ──Invoke──▶ your function
```

The role trusts Tamtree **only together with this connection's External ID**.
That is what stops another Tamtree workspace from using your role even if it
learns the role's ARN. Tamtree generates the External ID, and nobody can edit
it.

## 1. Create the connection

1. Open **Credentials** → **New**, and choose **AWS role**.
2. Give it a name. Set **Default region** to the region your functions run in,
   e.g. `ap-southeast-2`.
3. Leave **Role ARN** empty and **Save**.

Role ARN is optional at this point because the role does not exist yet: its
trust policy needs the External ID, and the External ID only exists once the
connection is saved. Saving takes you to the connection's edit page.

## 2. Create the role in your AWS account

The edit page has a section called **Set up the role in AWS**. It shows:

- the connection's **External ID**;
- **Tamtree's AWS principal**, the identity your role will trust;
- either a **Launch in AWS** button, or a **CLI command** with a **Download
  template** button. The button appears only when the operator has published
  the template (see [the last section](#for-whoever-runs-tamtree)).

With **Launch in AWS**, sign in to the account your functions live in, check
the stack's parameters and create it.

With the **CLI command**, download the template, then run the command from the
folder you saved it in. **Add `--profile` and `--region`** for the account your
functions live in. Write your own values in place of each `<…>`, angle
brackets included: e.g. `--profile my-aws --region ap-southeast-2`.

```sh
aws cloudformation deploy --profile <your-profile> --region <your-region> \
  --stack-name tamtree-functions-1a2b3c4d \
  --template-file tamtree-lambda-role.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides TamtreePrincipalArn=<shown on the page> \
    ExternalId=<shown on the page> RoleName=tamtree-functions-1a2b3c4d
```

!!! warning "Check which account you are deploying into"
    Without `--profile`, the AWS CLI uses your default profile. If that is a
    different account, the role is created there, and Tamtree cannot reach your
    functions. `aws sts get-caller-identity --profile <your-profile>` shows the
    account before you deploy.

The stack and the role are both named `tamtree-functions-` plus the first
eight characters of the External ID. Each connection gets its own, because
each role trusts a different External ID.

### What the role can do

The template creates one IAM role that:

- can be assumed only by Tamtree's principal, and only with this connection's
  External ID;
- can list your Lambda functions;
- can invoke, and read the configuration of, **functions whose names start with
  `tamtree-`**, and nothing else.

To let Tamtree call functions with another prefix, add
`FunctionNamePrefix=<prefix>` to `--parameter-overrides`. An empty prefix allows
every function in the account. A function outside the prefix still shows in the
step's list, because the role can list every function, but calling it fails
with an access-denied error.

## 3. Paste the role ARN and test

When the stack is created, read its `RoleArn` output:

```sh
aws cloudformation describe-stacks --profile <your-profile> --region <your-region> \
  --stack-name tamtree-functions-1a2b3c4d \
  --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" --output text
```

Paste it into **Role ARN** on the connection's edit page, **Save**, then click
**Test**. A passing test names the role session it reached:

> connected as arn:aws:sts::123456789012:assumed-role/tamtree-functions-1a2b3c4d/tamtree-connection-test — the role requires this connection's External ID

Check that the account and role are the ones you meant. The test checks two things: that Tamtree can assume the role **with** the
External ID, and that the role **refuses** Tamtree without it. If it fails:

| The test says | What to do |
|---|---|
| *this AWS role connection has no role ARN yet…* | Paste the stack's `RoleArn` output into Role ARN and save, or create the role first (step 2). |
| *…lets Tamtree in without an External ID…* | The role's trust policy is missing the `sts:ExternalId` condition. Use the template, or add the condition. |
| *…not authorized to perform sts:AssumeRole…* | Check that the stack was deployed into the right account with this connection's External ID. On a self-host, also check Tamtree's own permission (see [the last section](#for-whoever-runs-tamtree)). |
| *this role is in Tamtree's own AWS account…* | Hosted Tamtree does not assume roles in its own account. Create the role in your account. |

## 4. Use it in a step

In the Cloud Function step, set **Where it runs** to **AWS Lambda**, then:

- **Connection:** one list holds both kinds, each labelled with its kind
  (*Prod role · AWS role*, *Dev keys · AWS access keys*). Pick the role.
  Choosing a connection clears any other one the step had. **Create new** next
  to the list opens the form for either kind.
- **Region:** pick a region, or leave **Connection's default** to use the
  connection's Default region. Turn on **ƒx As expression** to take the region
  from data.
- **Function:** pick from the functions the connection can see, or type the name
  of one it can call but not list.

Then run the step. Each run assumes the role with a session named
`tamtree-<run id>`. The temporary keys are reused for later calls until most of
their hour is used, so CloudTrail in your account shows one `AssumeRole` per
role and region every so often, not one per call. Test calls show as
`tamtree-connection-test`.

!!! tip "Waiting for a callback"
    If the step waits for a callback, set the function's **asynchronous retry
    attempts** to 0 in Lambda. Otherwise Lambda may run a failed call up to two
    more times, and bill for each. The step's first log line warns you when the
    retries are not 0.

## Removing access

Delete the stack, or just the role:

```sh
aws cloudformation delete-stack --profile <your-profile> --region <your-region> \
  --stack-name tamtree-functions-1a2b3c4d
```

No keys exist to rotate or leak. Temporary keys Tamtree already holds stay
valid until they expire, at most an hour. To cut those off at once too, use
**Revoke active sessions** on the role in the IAM console before deleting it.

## For whoever runs Tamtree

Hosted Tamtree already has an AWS identity; skip this section. A self-hosted
Tamtree needs one of its own: the **principal** that your customers' roles
trust, and that assumes them. Until it has one, the setup screen cannot show a
principal, and every role connection's Test fails.

The rules:

- **It must be an IAM user or role.** AWS refuses `AssumeRole` from an
  account's root credentials, including a root `aws login` profile.
- **It needs permission to assume the roles:** `sts:AssumeRole` on
  `arn:aws:iam::*:role/tamtree-functions-*`, or on the accounts you expect. The
  role names are fixed for this reason, so the policy can match them by prefix.
- **Both the api and the worker use it.** The api runs **Test** and shows the
  principal on the setup screen; the worker makes the calls.
- **`TAMTREE_AWS_PRINCIPAL_ARN`** pins the principal shown on the setup screen.
  When it is blank, Tamtree asks AWS who it is, which gives the right answer for
  everything below.

Which identity to use depends on where Tamtree runs:

| Tamtree runs on | Identity | What to do |
|---|---|---|
| EC2, ECS or EKS | The instance, task or service-account role | Add the policy from step 1 to that role. Set no keys. |
| Anywhere else: a laptop, a plain VM, Docker Compose | An IAM user with an access key | Steps 1–3 below. |

### 1. Create an IAM user for Tamtree

Run these with your own admin profile (`my-aws` in the
[getting-started guide](cloud-functions-start.md#step-4-create-a-cli-profile)).
Create the user in the account Tamtree belongs to, which need not be the
account your functions are in:

```sh
aws iam create-user --profile my-aws --user-name tamtree-server

aws iam put-user-policy --profile my-aws --user-name tamtree-server \
  --policy-name tamtree-assume-function-roles \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"sts:AssumeRole","Resource":"arn:aws:iam::*:role/tamtree-functions-*"}]}'

aws iam create-access-key --profile my-aws --user-name tamtree-server
```

The last command prints an `AccessKeyId` and a `SecretAccessKey`. Copy both now:
AWS never shows the secret again.

### 2. Create the `tamtree` CLI profile

Save the key as a profile of its own, so Tamtree never runs as your admin user:

```sh
aws configure --profile tamtree
```

It asks four questions. Paste the access key ID and the secret access key, type
your region (e.g. `ap-southeast-2`), and press Enter for the output format.
Then check it:

```sh
aws sts get-caller-identity --profile tamtree --query Arn --output text
```

It should print `arn:aws:iam::<account>:user/tamtree-server`. That ARN is
Tamtree's principal.

### 3. Start Tamtree with it

=== "From source (`make dev`)"

    Set the profile in **every** terminal that starts Tamtree: the one for
    `make dev` (the api) and the one for `make worker`.

    ```sh
    # terminal 1: the api
    export AWS_PROFILE=tamtree
    export TAMTREE_AWS_PRINCIPAL_ARN=arn:aws:iam::<account>:user/tamtree-server
    make dev
    ```

    ```sh
    # terminal 2: the worker
    export AWS_PROFILE=tamtree
    export TAMTREE_AWS_PRINCIPAL_ARN=arn:aws:iam::<account>:user/tamtree-server
    make worker
    ```

    A process started without them has no identity: its setup screen shows no
    principal, or its role calls fail.

=== "Docker Compose"

    The containers cannot see your `~/.aws` folder, so give them the key
    itself. Add it to `deploy/docker/.env`, the file the [quickstart](../quickstart.md)
    created:

    ```sh
    AWS_ACCESS_KEY_ID=<the AccessKeyId>
    AWS_SECRET_ACCESS_KEY=<the SecretAccessKey>
    ```

    Then `docker compose up -d` again. The shared `x-app-env` block already
    passes both variables to the api and the workers. Leave
    `TAMTREE_AWS_PRINCIPAL_ARN` unset: Tamtree asks AWS and gets the same ARN.

    These two variables are also what an `s3://` object store signs with. If
    you already use them for AWS S3, add the step 1 policy to that IAM user
    instead of creating `tamtree-server`. If they hold MinIO keys, they cannot
    also be an AWS identity: run Tamtree on EC2 with an instance role, or use
    [access keys](cloud-functions-access-keys.md) connections instead.

Open a role connection's edit page: **Tamtree's AWS principal** should show the
ARN from step 2. Its Test now works once the customer's role exists.

### One-click Launch in AWS

**`TAMTREE_AWS_TEMPLATE_URL`** turns the CLI command on the setup screen into a
one-click **Launch in AWS** button. CloudFormation quick-create needs the
template in S3: publish `tamtree-lambda-role.yaml` there and set this to its
URL.

### Roles in Tamtree's own account

A self-host may use a role in its own account. Hosted Tamtree refuses one, at
save, at Test and at call: such a role belongs to the operator, and one that
trusted Tamtree's principal without an External ID condition would give every
tenant its rights.

See [Environment variables](../reference/env-vars.md) for both settings.
