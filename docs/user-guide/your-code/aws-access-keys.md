# Calling an AWS Lambda function with AWS access keys

Let a Cloud Function step call functions in your AWS account with the access key of an IAM user.

!!! info "Before you start"
    For people building workflows that call code in their own AWS account. You need the AWS command-line tool with a profile for the account your functions live in, allowed to create IAM users. New to AWS? Do steps 1 to 5 of [Your first AWS Lambda function, from zero](cloud-functions-start.md) first.

A **Cloud Function** step calls a function in your own cloud account and turns
its reply into items. On AWS Lambda it needs a **connection**. This page covers
the **AWS access keys** connection: you create an IAM user, give Tamtree its
access key and secret, and Tamtree calls Lambda with them.

| | AWS access keys (this page) | [AWS role](aws-role.md) |
|---|---|---|
| What you give Tamtree | An IAM user's access key and secret | A role ARN |
| What Tamtree stores | The key and secret, encrypted | Nothing secret: the role ARN and an External ID |
| Setup on Tamtree's side | None | The operator gives Tamtree an AWS identity |
| Revoking access | Deactivate or delete the key | Delete the role |

Access keys are the quickest way to try a Cloud Function step, and the only
option when your Tamtree has no AWS identity of its own. They are long-lived,
so for production prefer the [AWS role](aws-role.md) connection, which
stores no secret at all.

```
Tamtree ──access key + secret──▶ Lambda in your account ──Invoke──▶ your function
```

## 1. Create an IAM user for Tamtree

Give Tamtree a user of its own, never your own keys or the account's root keys.
This policy lets it list your functions and call only those whose names start
with `tamtree-`.

Write your own values in place of each `<…>`, angle brackets included: your
profile (e.g. `my-aws`) for `<your-profile>`, and your region (e.g.
`ap-southeast-2`) for `<your-region>`. Run the commands one block at a time,
from any folder:

```sh
ACCOUNT=$(aws sts get-caller-identity --profile <your-profile> --query Account --output text)

cat > tamtree-lambda-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "lambda:ListFunctions", "Resource": "*" },
    { "Effect": "Allow",
      "Action": ["lambda:InvokeFunction", "lambda:GetFunctionEventInvokeConfig"],
      "Resource": "arn:aws:lambda:<your-region>:${ACCOUNT}:function:tamtree-*" }
  ]
}
EOF

aws iam create-user --profile <your-profile> --user-name tamtree-lambda
aws iam put-user-policy --profile <your-profile> --user-name tamtree-lambda \
  --policy-name tamtree-lambda --policy-document file://tamtree-lambda-policy.json
aws iam create-access-key --profile <your-profile> --user-name tamtree-lambda
```

The last command prints an `AccessKeyId` and a `SecretAccessKey`. Copy both now:
AWS never shows the secret again.

What each permission is for:

| Permission | Used for | Without it |
|---|---|---|
| `lambda:ListFunctions` | The step's list of functions | The list is empty; you can still type a function's name |
| `lambda:InvokeFunction` | Calling the function | Every call fails with an access-denied error |
| `lambda:GetFunctionEventInvokeConfig` | The warning about Lambda's own retries, for steps that wait for a callback | No warning; calls still work |

`ListFunctions` cannot be limited to particular functions in AWS, so a function
outside the `tamtree-` prefix still shows in the list, but calling it fails. To
allow another prefix, change `tamtree-*` in the policy; `*` allows every
function in the region.

!!! warning "Check which account you are creating the user in"
    Without `--profile`, the AWS CLI uses your default profile. If that is a
    different account, the keys belong there and see none of your functions.
    `aws sts get-caller-identity --profile <your-profile>` shows the account
    first.

## 2. Create the connection

1. Open **Credentials** → **New**, and choose **AWS access keys**.
2. Give it a name, and paste the **AWS access key ID** and **AWS secret access
   key**.
3. Set **AWS region** to the region your functions run in, e.g.
   `ap-southeast-2`. Left blank, every step has to pick its own region.
4. Leave **AWS session token** empty. It is only for temporary keys, which
   expire and would stop the step working.
5. **Save**.

A Bedrock model does not use this connection: it signs in with an AWS role
connection, or stores its own key on the model profile. See
[Using a model on AWS Bedrock](../models/bedrock.md).

## 3. Test the connection

Click **Test** on the connection. A passing test names whose keys they are:

> connected as arn:aws:iam::123456789012:user/tamtree-lambda

Check that the account and user are the ones you meant. The test asks AWS who
the keys belong to, which needs no permission at all: it proves the keys are
live, not that they may call Lambda. The first call from a step proves that.

| What you see | What to do |
|---|---|
| *AWS refused these keys (InvalidClientTokenId)* | The key ID is wrong, or the key was deleted or deactivated. Paste it again, or create a new key. |
| *AWS refused these keys (SignatureDoesNotMatch)* | The secret is wrong. Paste it again; if it is lost, create a new key. |
| *could not reach AWS (…)* | Tamtree could not connect to AWS STS. Check the AWS region and the server's outbound network. |
| The test passes, but the account is not yours | The keys belong to another account. Create the user in the right one (step 1). |

## 4. Use it in a step

In the Cloud Function step, set **Where it runs** to **AWS Lambda**, then:

- **Connection:** one list holds both kinds, each labelled with its kind
  (*Dev keys · AWS access keys*, *Prod role · AWS role*). Pick your access
  keys. Choosing a connection clears any other one the step had. **Create
  new** next to the list opens the form for either kind.
- **Region:** pick a region, or leave **Connection's default** to use the
  connection's AWS region.
- **Function:** pick from the functions the keys can list, or type the name of
  one they can call but not list.

Then click **Call your function**. Calls from the editor are draft runs: the
function receives `run.mode` as `"test"`, and `"live"` once the flow is
published and run.

If a call fails with an access-denied error, the function is outside the
policy's prefix or region. Widen the `Resource` in the user's policy, or rename
the function.

!!! tip "Waiting for a callback"
    If the step waits for a callback, set the function's **asynchronous retry
    attempts** to 0 in Lambda. Otherwise Lambda may run a failed call up to two
    more times, and bill for each. The step's first log line warns you when the
    retries are not 0, if the keys have `lambda:GetFunctionEventInvokeConfig`.

## Rotating and removing access

To rotate, create a second key for the user, paste it into the connection, run
**Test**, then delete the old key:

```sh
aws iam create-access-key --profile <your-profile> --user-name tamtree-lambda
aws iam delete-access-key --profile <your-profile> --user-name tamtree-lambda \
  --access-key-id <old key id>
```

To remove access, deactivate or delete the key. It stops working at once, and
every step using the connection fails until it has new keys:

```sh
aws iam update-access-key --profile <your-profile> --user-name tamtree-lambda \
  --access-key-id <key id> --status Inactive
```

To stop storing a key at all, move the steps to an
[AWS role](aws-role.md) connection and delete this one.
