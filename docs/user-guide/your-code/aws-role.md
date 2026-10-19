# Calling an AWS Lambda function with an AWS role

Let a Cloud Function step call functions in your AWS account through a role, so Tamtree never holds a long-lived key.

!!! info "Before you start"
    For people building workflows that call code in their own AWS account. You need the AWS command-line tool with a profile for the account your functions live in. New to AWS? Do steps 1 to 5 of [Your first AWS Lambda function, from zero](cloud-functions-start.md) first.

A **Cloud Function** step calls a function in your own cloud account and turns
its reply into items. On AWS Lambda it needs a **connection**, which can be one
of two kinds:

| Connection | What Tamtree stores | When to use it |
|---|---|---|
| **AWS role** | Nothing secret: a role ARN and an External ID | The recommended setup. Tamtree assumes a role in your account; you can revoke it by deleting the role. |
| **AWS access keys** | An access key and secret | Quick to try, but they are long-lived keys. See [Calling an AWS Lambda function with AWS access keys](aws-access-keys.md). |

This page walks through the AWS role connection. It takes about five minutes.

```
Tamtree's AWS identity ──AssumeRole + External ID──▶ role in your account ──Invoke──▶ your function
```

## 1. Set up the connection

Follow [Connecting to AWS with an AWS role](../workspace/credentials/aws-role.md)
up to and including **Test**. Under *What the role is for*, keep *Lambda
functions*, or choose *All* if Bedrock models or S3 steps should use this
connection too.

The role it creates can call only **functions whose names start with
`tamtree-`**. To allow another prefix, see
[What the role can do](../workspace/credentials/aws-role.md#what-the-role-can-do).

## 2. Use it in a step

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
role and region every so often, not one per call.

A function outside the role's prefix still shows in the list, because the role
can list every function, but calling it fails with an access-denied error.
Rename the function, or widen the prefix.

!!! tip "Waiting for a callback"
    If the step waits for a callback, set the function's **asynchronous retry
    attempts** to 0 in Lambda. Otherwise Lambda may run a failed call up to two
    more times, and bill for each. The step's first log line warns you when the
    retries are not 0.

## Removing access

Delete the stack, or just the role. Every step using the connection then fails.
[Removing access](../workspace/credentials/aws-role.md#removing-access) has the
command, and how to cut off keys Tamtree already holds.

## For whoever runs Tamtree

On a self-hosted Tamtree, role connections only work once the operator has given Tamtree an AWS identity of its own. [Cloud Functions: setting up Tamtree's AWS identity](../../self-hosting/advanced/cloud-functions-setup.md) shows how. If you use hosted Tamtree, its operator has done this.
