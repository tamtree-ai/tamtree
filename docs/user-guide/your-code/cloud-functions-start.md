# Your first AWS Lambda function, from zero

Create an AWS account and a first Lambda function, then have a Tamtree workflow call it and use its reply.

!!! info "Before you start"
    For anyone who wants a workflow to call their own code on AWS Lambda and has never used AWS. You need a computer with a terminal and a web browser, and a credit or debit card for the AWS sign-up. Nothing about AWS is assumed. Takes about 30 minutes the first time.

By the end of this page you will have:

1. an AWS account, and the AWS command-line tool signed in to it;
2. a small Lambda function that says hello;
3. a Tamtree connection that can reach it;
4. a flow whose Cloud Function step calls the function and gets its reply back
   as items.

It takes about 30 minutes the first time. The function costs nothing at this
scale: Lambda's free tier covers a million calls a month.

```
your flow ──▶ Cloud Function step ──(connection)──▶ AWS Lambda ──▶ your function
                     ▲                                                  │
                     └────────────────── items come back ───────────────┘
```

## Words you will meet

| Word | What it means here |
|---|---|
| **AWS account** | Your own space in AWS. Everything you create lives in one, and it has a 12-digit ID such as `123456789012`. |
| **Root user** | The email and password you signed up with. It can do anything, including close the account. Use it only for the first few steps. |
| **IAM user** | A login inside your account with only the permissions you give it. *IAM* is AWS's permission system. |
| **IAM role** | A set of permissions that a trusted identity, such as Tamtree, can borrow for a while. A role has no password and no keys. |
| **Access key** | A pair of strings, an *access key ID* and a *secret access key*, that let a program act as an IAM user. Treat the secret like a password. |
| **Region** | The AWS data centre your function runs in, such as `ap-southeast-2` (Sydney) or `us-east-1` (N. Virginia). Pick one close to you and use it everywhere. |
| **Lambda function** | A piece of code AWS runs when something calls it. You pay only while it runs. |
| **ARN** | A resource's full name in AWS, e.g. `arn:aws:iam::123456789012:role/tamtree-functions-1a2b3c4d`. |
| **AWS CLI** | AWS's command-line tool, `aws`. The commands on these pages use it. |
| **Profile** | A named sign-in the AWS CLI remembers, chosen with `--profile <name>`. With profiles, one computer can work with several accounts and never mix them up. |

## Step 1. Create an AWS account

Skip this step if you already have an account you may use.

1. Go to <https://aws.amazon.com> and choose **Create an AWS account**.
2. Enter an email address and an account name, confirm the email, and set a
   password. That email and password are the account's **root user**.
3. Enter your contact and card details and verify your phone number. Where
   AWS offers a choice of plans, the free one is enough for this page.
4. Sign in to the **AWS Management Console** (the website) as the root user.
5. **Protect the root user with multi-factor authentication (MFA).** Click your
   account name at the top right → **Security credentials** → **Assign MFA
   device**, and follow the steps with an authenticator app on your phone.

!!! tip "Choose your region now"
    The region menu sits at the top right of the console, next to your account
    name. Pick one and keep it for everything on this page. The examples use
    `ap-southeast-2`; wherever you see it, write your own region instead.

## Step 2. Create an everyday admin user

AWS advises against using the root user for daily work. Create an IAM user for
yourself and use it from here on.

1. In the console's search bar, type **IAM** and open it.
2. Choose **Users** → **Create user**.
3. **User name:** e.g. `admin-sam`. Tick **Provide user access to the AWS
   Management Console**, choose **I want to create an IAM user**, set a custom
   password and untick **Users must create a new password at next sign-in**.
   Choose **Next**.
4. Choose **Attach policies directly**, tick **AdministratorAccess**, choose
   **Next**, then **Create user**.
5. The last screen shows a **Console sign-in URL**, such as
   `https://123456789012.signin.aws.amazon.com/console`. Bookmark it.
6. Sign out, open that URL and sign in as `admin-sam`.

The IAM user can do everything this guide needs, but it cannot close the
account or change billing. Those still need the root user.

## Step 3. Install the AWS CLI

=== "macOS"

    Download and open the installer:
    <https://awscli.amazonaws.com/AWSCLIV2.pkg>. If you use Homebrew,
    `brew install awscli` works too.

=== "Windows"

    Download and run the installer:
    <https://awscli.amazonaws.com/AWSCLIV2.msi>. Then open a new **PowerShell**
    window.

=== "Linux"

    ```sh
    curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip
    unzip awscliv2.zip && sudo ./aws/install
    ```

    On an ARM machine, use `awscli-exe-linux-aarch64.zip`.

Check it in a new terminal window:

```sh
aws --version
```

It should print `aws-cli/2.32.0` or newer. With an older version, `aws login`
in the next step does not exist: install the CLI again to update it.

## Step 4. Create a CLI profile

A profile is the CLI's saved sign-in. This step creates one called `my-aws`.
Every command on these pages then says `--profile my-aws`, so it always runs
against the account you meant.

```sh
aws login --profile my-aws
```

1. The CLI asks for a **region**. Type yours, e.g. `ap-southeast-2`, and press
   Enter.
2. A browser window opens. Sign in as `admin-sam` (step 2) and allow the
   request.
3. The terminal says you are signed in.

Check which account and user the profile reaches:

```sh
aws sts get-caller-identity --profile my-aws
```

```json
{
    "UserId": "AIDA…",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:user/admin-sam"
}
```

`Account` is your account ID, and `Arn` ends with your IAM user. If either is
wrong, run `aws login --profile my-aws` again and sign in as the right user.

The CLI keeps no password or long-lived key: it holds short-lived credentials
and renews them itself while your console sign-in lasts. When that runs out,
commands fail with a message about expired credentials; run
`aws login --profile my-aws` again.

On a machine without a browser, such as a server you reach over SSH, run
`aws login --profile my-aws --remote`. It prints a link to open on another
device and asks you to paste back the code shown after you sign in.

??? note "Using access keys instead of `aws login`"
    `aws login` keeps no long-lived secret on your computer, so prefer it. If
    your organisation does not allow it, create an
    access key for `admin-sam` (IAM → **Users** → `admin-sam` → **Security
    credentials** → **Create access key** → **Command Line Interface (CLI)**),
    then run:

    ```sh
    aws configure --profile my-aws
    ```

    It asks for the access key ID, the secret access key, the default region
    (e.g. `ap-southeast-2`) and an output format (press Enter for `json`).
    Delete that key when you no longer need it.

!!! tip "See your profiles"
    `aws configure list-profiles` lists every profile on this computer. Each
    one's settings are kept in `~/.aws/config` (`%UserProfile%\.aws\config` on
    Windows).

## Step 5. Create the function

The console is the easiest place to create your first function.

1. In the console (signed in as `admin-sam`, your region selected at the top
   right), search for **Lambda** and open it.
2. Choose **Create function** → **Author from scratch**.
3. **Function name:** `tamtree-hello`. **The name must start with `tamtree-`**:
   the permissions you give Tamtree in step 6 allow only functions with that
   prefix.
4. **Runtime:** the newest **Python 3** in the list. Leave everything else as
   it is, and choose **Create function**. Lambda also creates a small
   *execution role* that lets the function write its logs.
5. In the **Code** tab, open `lambda_function.py`, replace everything in it
   with the code below, and choose **Deploy**.

```python
def lambda_handler(event, context):
    # Tamtree sends the step's items, its Inputs and the flow's variables.
    name = event.get("inputs", {}).get("name", "world")

    items = []
    for item in event.get("items", []):
        data = dict(item.get("json", {}))
        data["greeting"] = f"Hello, {name}!"
        items.append({"json": data})

    # Whatever "items" holds becomes the step's output.
    return {"items": items, "logs": [f"greeted {len(items)} item(s)"]}
```

To try it in Lambda first, open the **Test** tab, paste this as the event JSON
and choose **Test**:

```json
{"items": [{"json": {"order_id": 17}}], "inputs": {"name": "Sam"}}
```

The result should be
`{"items": [{"json": {"order_id": 17, "greeting": "Hello, Sam!"}}], …}`.

??? note "Creating the same function from the CLI"
    Save the code above as `lambda_function.py`, then:

    ```sh
    ACCOUNT=$(aws sts get-caller-identity --profile my-aws --query Account --output text)

    aws iam create-role --profile my-aws --role-name tamtree-hello-exec \
      --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
    aws iam attach-role-policy --profile my-aws --role-name tamtree-hello-exec \
      --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

    zip fn.zip lambda_function.py
    aws lambda create-function --profile my-aws --region ap-southeast-2 \
      --function-name tamtree-hello --runtime python3.12 \
      --handler lambda_function.lambda_handler --zip-file fileb://fn.zip \
      --role "arn:aws:iam::${ACCOUNT}:role/tamtree-hello-exec"
    ```

    If `create-function` says Lambda cannot assume the role, wait ten seconds
    for IAM to catch up and run it again.

## Step 6. Connect Tamtree to your account

Tamtree needs a **connection** that is allowed to call your function. There
are two kinds. Choose one, follow its page up to and including **Test the
connection**, then come back here for step 7.

| | [AWS access keys](aws-access-keys.md) | [AWS role](aws-role.md) |
|---|---|---|
| Good for | Trying it out; a Tamtree that has no AWS identity of its own | Production |
| What you create in AWS | An IAM user and an access key | A role, made for you by a ready-made template |
| What Tamtree keeps | The key and secret, encrypted | No secret: only the role's ARN |
| Works on a self-hosted Tamtree | Always | Only once whoever runs it has given Tamtree an AWS identity ([how](../../self-hosting/advanced/cloud-functions-setup.md)) |

Both pages use `--profile <your-profile>` and `<your-region>` in their
commands. Write `my-aws` and your region there, e.g. `--profile my-aws` and
`ap-southeast-2`.

**Not sure? Start with access keys.** They work everywhere. You can move the
step to a role later without changing the function.

## Step 7. Call the function from a flow

1. Create a new flow and start it with a **Manual** trigger.
2. Add a **Cloud Function** step after the trigger and open it.
3. Fill it in:

    | Field | Set it to |
    |---|---|
    | **Where it runs** | AWS Lambda |
    | **Connection** | The connection from step 6 |
    | **Region** | Leave **Connection's default**, or pick your region |
    | **Function** | `tamtree-hello` (pick it from the list) |
    | **Send** | Items, inputs and variables |
    | **Inputs** | Add one row: name `name`, value `Sam` |
    | **Wait for** | The result |

4. Click **Call your function**.

The step's output has one item per item it received, each with
`"greeting": "Hello, Sam!"` added. Its log shows `greeted 1 item(s)`, followed
by the end of the function's own Lambda log.

Calls from the editor are **draft runs**: the function sees `run.mode` as
`"test"`. It sees `"live"` once the flow is published and run.

From here, change the function to do real work: read the incoming items, call
your own services, and return the items the next step should get.

## What your function receives and returns

With **Send** set to *Items, inputs and variables*, the function receives one
JSON object, the same shape a Code step sees:

```json
{
  "v": 1,
  "items": [{"json": {"order_id": 17}}],
  "inputs": {"name": "Sam"},
  "variables": {"region": "eu"},
  "run": {"run_id": "0192…", "step_id": "cloud_function_1", "attempt": 1,
          "mode": "test", "workspace_id": "0191…"},
  "idempotency_key": "b3f1…"
}
```

| Field | What it holds |
|---|---|
| `items` | The items that reached the step, each with its data under `json`. A file arrives under `binary`, as a download `url` that lasts for the step's **File links last** setting (15 minutes by default). See [Files in and out](#files-in-and-out). |
| `inputs` | The step's **Inputs** rows, with any expressions already worked out. |
| `variables` | The flow's variables, read-only. |
| `run` | Which run and step this is. `attempt` counts retries; `mode` is `"test"` or `"live"`. |
| `idempotency_key` | The same on every retry of the same call. Use it to avoid doing the work twice. |
| `callback` | Only when **Wait for** is *A callback when it finishes*: the `url` to POST the result to. |

The function returns:

```json
{"items": [{"json": {"anything": "you like"}}],
 "logs": ["optional lines for the step's log"],
 "findings": [],
 "error": null}
```

- **`items`** becomes the step's output. A bare list (`[{...}, {...}]`) works
  too, and an item without a `json` key is wrapped in one.
- **`logs`** is optional; the lines show on the step.
- **`error`** fails the step on purpose:
  `{"message": "customer not found", "code": "not-found", "retryable": false}`.
  The step error shows the message, with the `code` in brackets when you send
  one. With `"retryable": false` the step fails at once, without using its
  retry setting: say this when the same input will always fail. With
  `"retryable": true`, or with no `retryable`, the step's retry setting applies.
- **`findings`** is optional: what your function found about its input, one
  object each. Send them with an `error` to say what was wrong, or with
  `items` to pass on warnings. See [Findings](#findings).

### Findings

A finding is one thing your function checked and has something to say about:

```json
{"level": "error",
 "message": "june's face leaves the safe area at 31.33 s",
 "check": "faces-safe",
 "path": "items[0].json.skit.beats[10]",
 "at": {"frame": 940}}
```

| Field | What it holds |
|---|---|
| `level` | `"error"`, `"warning"` or `"info"`. |
| `message` | One sentence for the person reading the run. |
| `check` | Optional. Your own name for the rule, such as `faces-safe`. |
| `path` | Optional. Where in the request the problem is, written the way the data picker writes paths: `items[0].json.order.lines[2]`. In the run view it opens the step's **Input** at that value. |
| `at` | Optional. Anything else that locates the problem, such as a frame or a row number. Each key shows as a small label. |

The step keeps up to 100 findings, errors first. In the run view they show as
rows at the top of the step's **Logs**, and a failed step shows its first
error under the error message. A finding that doesn't fit this shape is
dropped, with a line in the step's log saying so; it never fails the step.

To handle a rejection inside the workflow, set the step's *When it fails anyway*
to **Send it down the error output** (or **Carry on to the next step**). The item
that goes on carries the error and the same findings:

```json
{
  "error": {"code": "StepExecutionError", "message": "Cloud Function: the function reported an error [check-failed]: …"},
  "findings": [{"level": "error", "message": "june leaves the safe area", "path": "items[0].json.beats[10]"}]
}
```

`findings` is left out when the function reported none. A step on that branch
can read `{{ $json.findings }}`. For example, it can send them back to the step
that wrote the input, with a request to revise it.

An older Tamtree ignores `findings`. If your function also has to work with
one, send each finding as a JSON line in `logs` as well. A Tamtree that reads
`findings` doesn't show those lines twice.

### Check first

If your function does slow or costly work, it can also offer a quick check.
Set the step's *Check first* to **Check, then run** and Tamtree makes two
calls. The first is the usual request plus `"check_only": true`. Your function
validates the input, skips the real work, and answers with its findings and
`"checked": true`:

```python
def handler(event, context):
    problems = validate(event["items"])          # your own rules
    if event.get("check_only"):
        return {"checked": True, "findings": problems}
    ...                                          # the real work
```

If any finding has `"level": "error"`, the step fails there. A retry won't
help, so it doesn't retry. Otherwise Tamtree makes the real call. A finding the
real call reports again shows only once. **Only check** makes the check call
and passes the items on unchanged, which is useful as a separate step ahead of
an expensive one.

A reply to a check call that doesn't say `"checked": true` fails the step. The
function ignored `check_only`, which means it has just done the full work.
Turn *Check first* on only for a function that supports it.

A check sees only what the request has. A rule that depends on something the
real work produces can't be checked early. For example, timing that depends
on generated audio has to wait for the real call.

### Describe your function

Your function can also tell Tamtree what it takes and what it returns. When
it receives `{"v": 1, "describe": true}`, it answers with two schemas and does
no work:

```python
def handler(event, context):
    if event.get("describe"):
        return {
            "input_schema": {"type": "object",
                             "properties": {"topic": {"type": "string"}},
                             "required": ["topic"]},
            "output_schema": {"type": "object",
                              "properties": {"video_url": {"type": "string"}}},
        }
    ...
```

`input_schema` describes the request's `inputs`, and `output_schema` describes
the `json` of one returned item. Both use `type`, `properties`, `items` and
`required` only, with no `$ref`.

In the step's **Shapes** card, **Ask the function** sends that call and fills
in *Inputs it expects* and *Returned items — expected shape*. Running the step <!-- docs-lint: quote -->
from the editor asks too, but fills only a shape that's still empty, so a
shape you typed is kept. Saving a flow never calls your function.

Later steps offer the returned fields before the step has run. If a run returns
something different, the data picker reports it as drift. The panel also warns
when the function expects an input that *Inputs* doesn't send. Tamtree never
enforces these schemas. A function that doesn't answer `describe` still works;
you can type the shapes yourself.

### Files in and out

A file attached to an item reaches the function under that item's `binary`,
by name:

```json
{"json": {"title": "Fine"},
 "binary": {"mp4": {"url": "https://…", "file_name": "out.mp4",
                    "mime_type": "video/mp4", "size_bytes": 4200000,
                    "expires_at": "2026-10-19T12:15:00Z",
                    "s3": {"bucket": "renders", "key": "jobs/1/out.mp4"}}}}
```

Download it from `url` before `expires_at`. When the file is in S3, `s3`
also names its bucket and key, so a function in the same AWS account can read
it with its own role instead. Files can be sent only when Tamtree keeps its
files in S3; a self-hosted Tamtree that keeps them on disk refuses the step.

A function returns files the same way: put them under an item's `binary`, each
with at least a `url`. They become attachments that later steps read as
`$binary.<name>`, for example in an S3 **Put object** step or another Cloud Function.
Nothing is copied into Tamtree until a step reads the file. Two settings on the
step help with links that expire:

- **Files connection:** an [AWS role made for Storage](../workspace/credentials/aws-role.md#what-the-role-can-do),
  or AWS S3 keys, that can read your bucket. A returned file that also has
  `s3: {"bucket": …, "key": …}` is then read from there whenever a later step
  needs it, however long after the link has expired.
- **Fetch reply files:** *Right away* copies every returned file before the
  step finishes, while its link still works.

If returned files show up only under `json._files` and never as attachments,
the Tamtree you use can't sign them yet. Ask whoever runs it to set
`TAMTREE_BINARY_SOURCE_KEY` ([Files that functions return](../../self-hosting/advanced/cloud-functions-setup.md#files-that-functions-return)).

Returned links also stay under the item's `json._files` for now. That copy will
be removed in a later version, so read files from `$binary`.

To call a function written for something else, set **Send** to **A body I
build**. The function then gets exactly the **Body** you write, and its reply
becomes the items: a list gives one item per element, an object gives one item.

## When something goes wrong

| What you see | What to do |
|---|---|
| `aws: command not found` | The CLI is not installed, or the terminal was opened before it was. Open a new terminal window (step 3). |
| `aws: error: argument command: Invalid choice … 'login'` | Your CLI is older than 2.32. Install it again (step 3). |
| A command complains about expired or missing credentials | Run `aws login --profile my-aws` again (step 4). |
| `get-caller-identity` shows an account you did not expect | You signed in to the wrong account. Run `aws login --profile my-aws` and sign in as the right user. |
| The step's **Function** list is empty | The function is in another region than the connection's, or the connection's permissions are wrong. Check the region at the top right of the Lambda console. |
| The call fails with *access denied* | The function's name does not start with `tamtree-`, or it is in another region than the one the permissions allow. |
| The call fails and quotes the function's reply | The function returned something other than the shape above. Try it in Lambda's **Test** tab (step 5). |
| The function raised an error | Its message is in the step's log. The full log is in CloudWatch: in the Lambda console, the function's **Monitor** tab → **View CloudWatch logs**. |
| The function rejected its input | The step error has the function's message. Its findings are at the top of the step's **Logs**, and a `path` on one opens the step's **Input** at the value it is about. If the function said a retry won't help, change the input and run again. |

## Cleaning up

To remove what this page created:

1. **Function:** Lambda console → `tamtree-hello` → **Actions** → **Delete**.
   This also stops all its costs. Its execution role (named
   `tamtree-hello-role-…`, or `tamtree-hello-exec` from the CLI) is left in IAM;
   delete it under **Roles** if you like.
2. **Connection:** follow *Removing access* on the page you used in step 6.
3. **CLI profile:** `aws logout --profile my-aws` signs it out. To forget it
   entirely, delete its `[profile my-aws]` section in `~/.aws/config`.
