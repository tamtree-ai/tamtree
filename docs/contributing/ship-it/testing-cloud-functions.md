# Testing Cloud Functions against real AWS

Prove a change to the Cloud Function step against real AWS Lambda, across two AWS accounts, for both kinds of connection.

!!! info "Before you start"
    For people changing the Cloud Function step, its AWS providers or the resume route. You need two AWS accounts you control, the AWS CLI, and the dev stack running (`make dev`, `make worker`). About an hour, including setup and clean-up.

The automated tests cover the Cloud Function step with a fake Lambda client and
a faked AssumeRole (`packages/nodes/tests/test_cloud_function.py`,
`test_functions_aws_lambda.py`) and a stand-in HTTPS function
(`e2e/cloud-functions-f1.spec.ts`, `e2e/cloud-functions-f2.spec.ts`). None of
them calls real Lambda, and none crosses an AWS account boundary. This manual
test does both, once for each connection type. Run it after changing how
Tamtree signs, assumes roles, invokes, or resumes.

| Account | Plays | CLI profile used below |
|---|---|---|
| **A** | Tamtree: the AWS identity the role connection assumes roles from | `tamtree`, an IAM user (never root: AWS refuses `AssumeRole` from root) |
| **B** | The customer: owns the function, the access key and the role | `fnb` |

The two connection types are tested separately. Access keys need no identity
on Tamtree's side; the role connection needs account A.

## The test function

Deploy one function in account B. It echoes what Tamtree sends, so every check
reads off its reply. Its name must start with `tamtree-`, because the role
template and the access-keys policy allow only that prefix.

```python
# app.py
def handler(event, context):
    cc = getattr(context, "client_context", None)
    print("IDEMPOTENCY", cc.custom if cc else None)
    if isinstance(event, dict) and event.get("v") == 1:
        if event.get("callback"):
            print("CALLBACK_URL", event["callback"]["url"])
            return None
        if event.get("inputs", {}).get("fail"):
            return {"items": [], "error": {"message": "asked to fail", "retryable": False}}
        return {
            "items": [{"json": {**i.get("json", {}), "seen_inputs": event["inputs"],
                                "mode": event["run"]["mode"], "attempt": event["run"]["attempt"]}}
                      for i in event["items"]],
            "logs": [f"run.mode={event['run']['mode']}", f"key={event['idempotency_key']}"],
        }
    return {"raw_echo": event}
```

```sh
P=(--profile fnb --region <region>)
B=$(aws sts get-caller-identity --profile fnb --query Account --output text)
aws iam create-role --profile fnb --role-name tamtree-echo-exec --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
aws iam attach-role-policy --profile fnb --role-name tamtree-echo-exec \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
zip fn.zip app.py
aws lambda create-function $P --function-name tamtree-echo --runtime python3.12 --architectures arm64 \
  --handler app.handler --zip-file fileb://fn.zip --role arn:aws:iam::${B}:role/tamtree-echo-exec
```

Leave the function's asynchronous retry setting at its default (2): the
callback check needs it. If `create-function` says Lambda cannot assume the
role, wait ten seconds for IAM to catch up and run it again.

!!! warning "zsh"
    The commands are written for zsh. An unquoted `$P` is not split into words,
    so option lists are arrays. `$B:role` reads as the `:r` modifier, so write
    `${B}` before a colon. Never type a placeholder such as `<B>` literally:
    zsh reads it as input redirection.

## Access keys connection

Set the connection up as [Calling an AWS Lambda function with AWS access
keys](../../user-guide/your-code/aws-access-keys.md) describes, with the IAM user in
account B. Start the stack with no AWS environment variables: the call must not
depend on Tamtree having an identity.

1. **Test** the connection. It must say *connected as* the user's ARN in
   account B. CloudTrail in B shows `GetCallerIdentity` by that user.
2. Build a flow: a **Manual trigger** with start data `{"order_id": 17}`, then a
   **Cloud Function** step on that connection, function `tamtree-echo`, Send
   *Items, inputs and variables*, Wait for *The result*. Add two inputs in ƒx:
   `threshold` = `{{ 0.8 }}` and `from_trigger` = `{{ $json['order_id'] }}`.
3. Run the checks under [What to check](#what-to-check), the sync, published and
   raw rows.

## AWS role connection

Start the stack with Tamtree's identity in account A, so both the API (Test,
setup screen) and the workers (calls) have it:

```sh
export AWS_PROFILE=tamtree TAMTREE_AWS_PRINCIPAL_ARN=arn:aws:iam::<account A>:user/<user>
make dev            # and, in another terminal:
make kill-workers && make worker
```

Then follow [Calling an AWS Lambda function with an AWS
role](../../user-guide/your-code/aws-role.md), deploying the stack into account B with
`--profile fnb`.

1. **Test** the connection before pasting the role ARN: it must say there is no
   role ARN yet.
2. After pasting it, **Test** must say *connected as* the assumed-role session
   in account B (`…:assumed-role/tamtree-functions-…/tamtree-connection-test`),
   *— the role requires this connection's External ID*. <!-- docs-lint: quote -->
3. Prove the refusal yourself. This must fail with `AccessDenied`:

   ```sh
   aws sts assume-role --profile tamtree --role-arn <role arn> --role-session-name nocheck
   ```

4. Use a new flow built as in the access-keys section, with the role picked in
   the step's Connection list. Run every row under [What to check](#what-to-check).
   CloudTrail in B shows `AssumeRole` from account A with the External ID, once
   per role and region while the temporary keys last.

## What to check

| Check | How | Expected |
|---|---|---|
| Sync envelope | **Call your function** in the editor | One item with `order_id: 17` and `seen_inputs: {"threshold": 0.8, "from_trigger": 17}` (numbers, not strings) |
| Draft mode | Same call | `mode: "test"`, `attempt: 1`, log line `run.mode=test` |
| Idempotency key | `aws logs tail /aws/lambda/tamtree-echo $P --since 10m \| grep IDEMPOTENCY` | The key matches the step's `key=` log line |
| Published run | Publish, then `POST /v1/flows/<id>/run` with an API key holding `run:flow` and body `{"input": {"order_id": 17}}` | `mode: "live"`. The editor's **Run** is always a draft run, and a published run ignores pinned start data |
| Reported failure | Add input `fail` = `true` | The step fails with *asked to fail*, though Lambda returned 200 |
| Raw mode | Send *A body I build*, Body row `greeting` = `hello` | `{"raw_echo": {"greeting": "hello"}}`, no envelope fields |
| Callback | Wait for *A callback when it finishes*, then **Run** (a Test call only captures) | The tile shows *Waiting for callback*; the function logs `CALLBACK_URL` |
| Resume | `curl -X POST -H 'content-type: application/json' -d '{"items":[{"json":{"done":true}}]}' '<callback url>'` | 202; the step succeeds with that item. The callback URL is `localhost`, which the function cannot reach, so post it yourself |
| Retry warning | The resumed step's logs | The first line warns that the function retries a failed async run 2 more times. Set the retries to 0 (`aws lambda put-function-event-invoke-config $P --function-name tamtree-echo --maximum-retry-attempts 0`), restart the worker, run again: no warning |

A plain input value is always sent as text, so `0.8` without ƒx arrives as
`"0.8"`, and a stray space before `{{` turns a reference into text too. Only a
value that is exactly one `{{ … }}` keeps its type.

## Clean up

```sh
aws cloudformation delete-stack $P --stack-name <role stack>
aws lambda delete-function $P --function-name tamtree-echo
aws iam detach-role-policy --profile fnb --role-name tamtree-echo-exec \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --profile fnb --role-name tamtree-echo-exec
```

Then delete the access-keys user as its page describes, the test connections in
Tamtree, and the API key used for the published run.
