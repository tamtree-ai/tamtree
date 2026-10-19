# Cloud Functions: setting up Tamtree's AWS identity

Give your Tamtree instance the AWS identity it needs before users can connect Cloud Function steps or Bedrock models to their own AWS accounts with a role.

!!! info "Before you start"
    For operators who run a Tamtree instance, self-hosted or hosted for others. If you use hosted Tamtree, skip this page: its operator has done it. You need an AWS account for Tamtree and the AWS command-line tool. Users then follow [Connecting to AWS with an AWS role](../../user-guide/workspace/credentials/aws-role.md). Takes about 20 minutes.

## What it is

Tamtree needs an AWS identity of its own: the **principal** that your
customers' roles trust, and that assumes them. Until it has one, the setup
screen cannot show a principal, and every role connection's Test fails.

One identity serves every workspace:

```mermaid
flowchart LR
  T["Tamtree<br/>one AWS identity"]
  T -- "AssumeRole + External ID A" --> RA["Customer A's role"] --> FA["A's functions"]
  T -- "AssumeRole + External ID B" --> RB["Customer B's role"] --> FB["B's functions"]
```

Each customer's role trusts that identity **only together with its own External
ID**, so workspace A can never assume customer B's role. Each call gets keys
that expire within an hour. Tamtree does not have to run on AWS for this: any
host works, as long as it has an AWS identity.

The rules:

- **It must be an IAM user or role.** AWS refuses `AssumeRole` from an
  account's root credentials, including a root `aws login` profile.
- **It needs permission to assume the roles:** `sts:AssumeRole` on
  `arn:aws:iam::*:role/tamtree-functions-*`,
  `arn:aws:iam::*:role/tamtree-bedrock-*` and
  `arn:aws:iam::*:role/tamtree-storage-*`, or on the accounts you expect. The
  role names are fixed for this reason, so the policy can match them by prefix.
  A role made for Lambda functions is named `tamtree-functions-…`, and one made
  for all purposes `tamtree-functions-all-…`, which the first pattern also
  matches. (Roles made from the former *Both* choice are named
  `tamtree-functions-bedrock-…` and keep working.)
  A role made only for Bedrock models is named `tamtree-bedrock-…`, and one made
  for storage (S3 buckets) `tamtree-storage-…`.
- **Both the api and the worker use it.** The api runs **Test** and shows the
  principal on the setup screen; the worker makes the calls.
- **`TAMTREE_AWS_PRINCIPAL_ARN` is optional.** When it is blank, Tamtree asks
  AWS who it is and shows that ARN on the setup screen. Set it only to pin that
  value:
    - **when the identity is a role with an IAM path**, such as
      `role/service/tamtree-api`. AWS's answer leaves the path out, so the ARN
      Tamtree works out from it would not match the role, and neither would the
      trust policies your customers create from it;
    - **on hosted Tamtree**, so the ARN every customer's trust policy names
      cannot change with a redeploy, and the setup screen still shows it while
      AWS is unreachable.

Which identity to use depends on where Tamtree runs:

| Tamtree runs on | Identity | What to do |
|---|---|---|
| EC2, ECS or EKS | The instance, task or service-account role | Add the policy from step 1 to that role. Set no keys. |
| Anywhere else: a laptop, a plain VM, Lightsail, Docker Compose | An IAM user with an access key | Steps 1 to 3 below. A Lightsail instance does come with a role, `AmazonLightsailInstanceRole`, but it belongs to AWS and you cannot give it permissions, so Lightsail needs a key too. If you host Tamtree for others, also put a [broker role](#put-a-broker-role-in-front-of-the-key) in front of the key. |

## 1. Create an IAM user for Tamtree

Run these with your own admin profile (`my-aws` in the
[getting-started guide](../../user-guide/your-code/cloud-functions-start.md#step-4-create-a-cli-profile)).
Create the user in the account Tamtree belongs to, which need not be the
account your functions are in:

```sh
aws iam create-user --profile my-aws --user-name tamtree-server

aws iam put-user-policy --profile my-aws --user-name tamtree-server \
  --policy-name tamtree-assume-function-roles \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"sts:AssumeRole","Resource":["arn:aws:iam::*:role/tamtree-functions-*","arn:aws:iam::*:role/tamtree-bedrock-*","arn:aws:iam::*:role/tamtree-storage-*"]}]}'

aws iam create-access-key --profile my-aws --user-name tamtree-server
```

The last command prints an `AccessKeyId` and a `SecretAccessKey`. Copy both now:
AWS never shows the secret again.

## 2. Create the `tamtree` CLI profile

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

## 3. Start Tamtree with it

=== "From source (`make dev`)"

    Set the profile in **every** terminal that starts Tamtree: the one for
    `make dev` (the api) and the one for `make worker`.

    ```sh
    # terminal 1: the api
    export AWS_PROFILE=tamtree
    make dev
    ```

    ```sh
    # terminal 2: the worker
    export AWS_PROFILE=tamtree
    make worker
    ```

    `AWS_PROFILE` is not a Tamtree setting. It tells the AWS SDK which key in
    `~/.aws` to use. A process started without it uses your `default` profile
    instead. If that is a root login, every role call fails, because AWS refuses
    `AssumeRole` from root. If it is a different IAM user, Tamtree shows that
    user as its principal. No `TAMTREE_AWS_PRINCIPAL_ARN` is needed: with the
    profile set, AWS reports `tamtree-server` anyway.

=== "Docker Compose (any server, Lightsail included)"

    The containers cannot see your `~/.aws` folder, so give them the key
    itself. Add it to `deploy/docker/.env`, the file the [quickstart](../../get-started/try-it.md)
    created:

    ```sh
    AWS_ACCESS_KEY_ID=<the AccessKeyId>
    AWS_SECRET_ACCESS_KEY=<the SecretAccessKey>
    ```

    Then `docker compose up -d` again. The shared `x-app-env` block already
    passes both variables to the api and the workers. Leave
    `TAMTREE_AWS_PRINCIPAL_ARN` unset: Tamtree asks AWS and gets the same ARN.
    On a server, `scripts/deploy_remote.sh` never copies `.env`, so edit the
    host's copy by hand. Then check what the container runs as:

    ```sh
    docker compose exec tamtree python -c "import boto3; print(boto3.client('sts').get_caller_identity()['Arn'])"
    ```

    It should print your IAM user. On Lightsail,
    `…:assumed-role/AmazonLightsailInstanceRole/…` means the key did not reach
    the container, so it fell back to the role AWS gives every instance.
    Tamtree never shows that role as its principal, and a role's Test says
    what is wrong. Fix the host's `.env`, then run
    `docker compose up -d --force-recreate tamtree`.

    **Check first that these two variables are free.** Cloud Functions shares
    them with two other parts of Tamtree: an `s3://` object store signs with
    them, and so does the backup job when its restic target is S3-compatible
    ([single server](../choose-a-setup/one-server.md)). The containers have one AWS
    identity, so all three get the same key. To see what is set already, run
    this in `deploy/docker/`:

    ```sh
    grep -E '^(AWS_ACCESS_KEY_ID|TAMTREE_OBJECT_STORE|RESTIC_REPOSITORY)=' .env
    ```

    | What is set | What to do |
    |---|---|
    | No `AWS_ACCESS_KEY_ID`, and neither of the other two uses S3 | Add the key as above. |
    | An AWS IAM user's key, for AWS S3 | Do not create `tamtree-server`. Add the step 1 policy to that IAM user instead. |
    | Keys for MinIO, Cloudflare R2, Backblaze B2 or another S3-compatible store | They cannot also be an AWS identity. Run Tamtree on EC2 with an instance role, or use [access keys](../../user-guide/your-code/aws-access-keys.md) connections. |

    The key in `.env` suits a server you run for yourself. On a server that
    hosts Tamtree for others, keep it out of `.env` and follow
    [Put a broker role in front of the key](#put-a-broker-role-in-front-of-the-key)
    instead.

Open a role connection's edit page: **Tamtree's AWS principal** should show the
ARN from step 2. Its Test now works once the customer's role exists.

## Hosting Tamtree for others

Role connections work the same on a hosted, multi-tenant Tamtree, on AWS or
off it. What differs is the identity you give it, and how you look after it:

| | A role (EC2, ECS, EKS) | A key on its own | A key behind a broker role |
|---|---|---|---|
| Where it fits | Tamtree runs on AWS | Lightsail, a VM, anywhere else | Lightsail, a VM, anywhere else |
| Credential | Short-lived; AWS replaces it | Long-lived; you replace it | Long-lived; you replace it |
| A leaked key can assume | Nothing that works off the host | Any customer role it is allowed | Only the broker role, and only from your server once you [lock it](#lock-the-key-to-the-servers-address) |
| Principal ARN | From AWS; pin it if the role has a path | `…:user/tamtree-server` | `…:role/tamtree-broker` |
| Moving to ECS or EKS later | Nothing moves | Every customer updates their role's trust | You update the broker's trust; customers change nothing |

Either way, the identity alone opens no customer's role. Each role also needs
its connection's External ID, which only Tamtree's database holds. A leaked key
together with a database dump does open them.

To run it:

1. **Give Tamtree an identity of its own**, holding only the step 1 policy.
   One that also signs for your object store or backups means a leak of
   either exposes both.
2. **Without an AWS role, put a broker role in front of the key**, as the next
   section shows. Customers' roles then trust the broker instead of the key.
3. **Pin `TAMTREE_AWS_PRINCIPAL_ARN`** to the ARN customers trust. If the
   identity ever stops reaching the process, customers still see the right
   principal, and calls fail with a message naming the problem.
4. **Decide whether to set `TAMTREE_DEPLOYMENT_PROFILE=hosted`**, as
   [described below](#decide-on-the-hosted-profile).

### Put a broker role in front of the key

A broker role sits between the key on your server and your customers' roles.
The key may assume the broker and nothing else. The broker is the principal
every customer's role trusts:

```mermaid
flowchart LR
  K["Key on the server<br/>user/tamtree-server"] -- "may only assume" --> B["role/tamtree-broker<br/>the principal customers trust"]
  B -- "AssumeRole + External ID A" --> RA["Customer A's role"]
  B -- "AssumeRole + External ID B" --> RB["Customer B's role"]
```

Do step 1 first. Then run these with your admin profile, in the account
that holds `tamtree-server`.

1. Create the role. Only `tamtree-server` may assume it:

    ```sh
    ACCOUNT=$(aws sts get-caller-identity --profile my-aws --query Account --output text)

    cat > broker-trust.json <<EOF
    {"Version":"2012-10-17","Statement":[{"Effect":"Allow",
      "Principal":{"AWS":"arn:aws:iam::${ACCOUNT}:user/tamtree-server"},
      "Action":"sts:AssumeRole"}]}
    EOF

    aws iam create-role --profile my-aws --role-name tamtree-broker \
      --max-session-duration 3600 \
      --assume-role-policy-document file://broker-trust.json
    ```

2. Give the role the step 1 permission, and refuse roles in your own account:

    ```sh
    cat > broker-permissions.json <<EOF
    {"Version":"2012-10-17","Statement":[
      {"Effect":"Allow","Action":"sts:AssumeRole",
       "Resource":["arn:aws:iam::*:role/tamtree-functions-*","arn:aws:iam::*:role/tamtree-bedrock-*","arn:aws:iam::*:role/tamtree-storage-*"]},
      {"Effect":"Deny","Action":"sts:AssumeRole",
       "Resource":"arn:aws:iam::${ACCOUNT}:role/*"}]}
    EOF

    aws iam put-role-policy --profile my-aws --role-name tamtree-broker \
      --policy-name tamtree-assume-customer-roles \
      --policy-document file://broker-permissions.json
    ```

    The `Deny` statement makes AWS refuse what hosted Tamtree already refuses
    itself: [roles in Tamtree's own account](#roles-in-tamtrees-own-account).
    Leave it out on a self-host whose functions are in the same account as
    Tamtree.

3. Let the user assume the broker. Its old policy stays until the check in
   step 6 passes, so the running Tamtree keeps working meanwhile:

    ```sh
    aws iam put-user-policy --profile my-aws --user-name tamtree-server \
      --policy-name tamtree-assume-broker \
      --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"sts:AssumeRole\",\"Resource\":\"arn:aws:iam::${ACCOUNT}:role/tamtree-broker\"}]}"
    ```

4. On the server, in `deploy/docker/`, move the key out of `.env` into two
   files. The AWS SDK reads them, uses the key to assume the broker, and makes
   every call as the broker. Put your account ID in place of `<account>`:

    ```sh
    umask 077

    cat > secrets/aws_credentials.txt <<'EOF'
    [tamtree-server]
    aws_access_key_id = <the AccessKeyId>
    aws_secret_access_key = <the SecretAccessKey>
    EOF

    cat > secrets/aws_config.txt <<'EOF'
    [default]
    role_arn = arn:aws:iam::<account>:role/tamtree-broker
    source_profile = tamtree-server
    role_session_name = tamtree
    EOF
    ```

    Create `docker-compose.aws.yml` beside them, which mounts both files into
    the app:

    ```yaml
    services:
      tamtree:
        environment:
          AWS_CONFIG_FILE: /run/secrets/aws_config
          AWS_SHARED_CREDENTIALS_FILE: /run/secrets/aws_credentials
        secrets:
          - aws_config
          - aws_credentials

    secrets:
      aws_config:
        file: ./secrets/aws_config.txt
      aws_credentials:
        file: ./secrets/aws_credentials.txt
    ```

    Then, in `.env`, delete the `AWS_ACCESS_KEY_ID` and
    `AWS_SECRET_ACCESS_KEY` lines and add these two:

    ```sh
    COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml:docker-compose.aws.yml
    TAMTREE_AWS_PRINCIPAL_ARN=arn:aws:iam::<account>:role/tamtree-broker
    ```

    !!! warning
        Keep `AWS_ACCESS_KEY_ID` out of `.env` from now on. When it is set, the
        AWS SDK uses the key directly and never assumes the broker, so every
        customer's role refuses Tamtree.

5. Let the app read the files, and restart it:

    ```sh
    gid=$(docker compose run --rm --no-deps -T --entrypoint id tamtree -g)
    sudo chgrp "$gid" secrets/aws_*.txt && chmod 640 secrets/aws_*.txt
    docker compose up -d --no-deps tamtree
    ```

    `scripts/deploy_remote.sh` sets the same permissions on every deploy, and
    it never copies or overwrites `.env`, `docker-compose.aws.yml` or
    `secrets/*.txt`.

    If systemd starts Tamtree with `tamtree.service`, its commands name the
    compose files with `-f`, and `-f` overrides `COMPOSE_FILE`. Remove the two
    `-f` options from its `ExecStart`, `ExecStop` and `ExecReload` lines so it
    reads `COMPOSE_FILE` from `.env`, then run `sudo systemctl daemon-reload`.

6. Check what the app runs as:

    ```sh
    docker compose exec tamtree python -c "import boto3; print(boto3.client('sts').get_caller_identity()['Arn'])"
    ```

    It should print `arn:aws:sts::<account>:assumed-role/tamtree-broker/tamtree`,
    and a role connection's page should show
    `arn:aws:iam::<account>:role/tamtree-broker` as **Tamtree's AWS principal**.
    Then remove the user's old permission, so the key reaches nothing but the
    broker:

    ```sh
    aws iam delete-user-policy --profile my-aws --user-name tamtree-server \
      --policy-name tamtree-assume-function-roles
    ```

AWS limits a session reached through another role to one hour. Tamtree renews
a role's keys before they expire, so users see no difference.

### Lock the key to the server's address

With a broker in place, a leaked key reaches only the broker. You can go
further and refuse the key from every address except your server's. This
needs an address that never changes. On Lightsail, that is a static IP:

```sh
aws lightsail allocate-static-ip --profile my-aws --static-ip-name tamtree-ip
aws lightsail attach-static-ip --profile my-aws --static-ip-name tamtree-ip \
  --instance-name <your instance>
aws lightsail get-static-ip --profile my-aws --static-ip-name tamtree-ip \
  --query staticIp.ipAddress --output text
```

!!! warning
    Attaching a static IP gives the instance a new public address, and the
    old one is released. Point your domain's A records at the new address
    straight away: users cannot reach Tamtree until DNS has caught up. Caddy
    keeps its certificates, because the hostnames do not change.

Then refuse the key from anywhere else:

```sh
aws iam put-user-policy --profile my-aws --user-name tamtree-server \
  --policy-name tamtree-only-from-server \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*","Condition":{"NotIpAddress":{"aws:SourceIp":"<the static IP>/32"}}}]}'
```

From then on the key works only from the server, so the `tamtree` CLI profile
from step 2 stops working on your own computer.

### Decide on the hosted profile

`TAMTREE_DEPLOYMENT_PROFILE=hosted` is for an instance whose tenants do not
trust each other, and it needs a **per-workspace App Runtime**:

- Code steps, and Run Code in the editor, run only on the workspace's own App
  Runtime, never in the shared worker. Curated Media, custom-code knowledge
  prep and the plugin-set screens are refused, and so is `*` as a chat
  widget's allowed site.
- The worker does not start without the App Runtime mTLS files:
  `TAMTREE_APP_RUNTIME_CA_FILE`, `TAMTREE_APP_RUNTIME_CERT_FILE` and
  `TAMTREE_APP_RUNTIME_KEY_FILE`.

A single server, Lightsail included, has no per-workspace runtimes, so it
stays at `self_host`. For role connections, that changes one thing: roles in
Tamtree's own account are allowed (see
[below](#roles-in-tamtrees-own-account)), unless the broker's `Deny`
statement refuses them. Workspaces are still kept apart, because the External
IDs do that under either profile. Under `hosted`, if you have only one AWS
account, test with a role in a second one.

### Replace the key now and then

An IAM user can hold two keys, so you can swap one without downtime. This
writes the new key straight into the server's credentials file, so it never
appears on your screen. The file keeps its
permissions, because the command overwrites it in place:

```sh
aws iam create-access-key --profile my-aws --user-name tamtree-server \
  --query 'AccessKey.[AccessKeyId,SecretAccessKey]' --output text \
  | awk '{print "[tamtree-server]\naws_access_key_id = " $1 "\naws_secret_access_key = " $2}' \
  | ssh <your server> 'cat > /opt/tamtree/deploy/docker/secrets/aws_credentials.txt'

ssh <your server> 'cd /opt/tamtree/deploy/docker && docker compose up -d --no-deps --force-recreate tamtree'
```

Without a broker, put the new key in `.env` instead and run
`docker compose up -d`.

Check the app as in step 6 above, then switch the old key off. Delete it once
nothing has broken; until then, `--status Active` brings it back:

```sh
aws iam update-access-key --profile my-aws --user-name tamtree-server \
  --access-key-id <the old AccessKeyId> --status Inactive
aws iam delete-access-key --profile my-aws --user-name tamtree-server \
  --access-key-id <the old AccessKeyId>
```

### Choose the principal before customers create roles

Every customer's role trusts the principal by its ARN. With a broker, that ARN
is `…:role/tamtree-broker`, and it stays the same when you replace the key or
move Tamtree to ECS or EKS: change the broker's trust policy to name the new
task or service role, and no customer changes anything.

Without a broker, moving from a key to a role changes the ARN, and every role
connection fails until its customer updates the trust. To update it, the
customer reruns the `aws cloudformation deploy` command from step 2 of
[Connecting to AWS with an AWS role](../../user-guide/workspace/credentials/aws-role.md#2-create-the-role-in-your-aws-account)
with the new `TamtreePrincipalArn`.

## One-click Launch in AWS

**`TAMTREE_AWS_TEMPLATE_URL`** turns the CLI command on the setup screen into a
one-click **Launch in AWS** button. CloudFormation quick-create needs the
template in S3, and each purpose on the setup screen has its own template:

| The role is for | Template |
|---|---|
| Lambda functions | `tamtree-lambda-role.yaml` |
| Bedrock models | `tamtree-bedrock-role.yaml` |
| Storage (S3 buckets) | `tamtree-storage-role.yaml` |
| All | `tamtree-all-role.yaml` |

Publish all four in one S3 folder, under these names, and set
`TAMTREE_AWS_TEMPLATE_URL` to the URL of `tamtree-lambda-role.yaml`. Tamtree
reads the other three from the same folder. If one is missing, its **Launch in
AWS** button opens a CloudFormation page that cannot load the template. The
files ship in the server package, under `tamtree_server/assets/aws/`, and the
setup screen's **Download template** button hands out the same ones. On Docker
Compose, set the variable in `deploy/docker/.env`, as you would
`TAMTREE_AWS_PRINCIPAL_ARN`.

## Files that functions return

A Cloud Function can return files, such as a rendered video in its own S3
bucket. Tamtree turns each one into an attachment that later steps read as a
file, and it fetches the file only when a step needs it. Tamtree signs these
attachments with a key of its own, **`TAMTREE_BINARY_SOURCE_KEY`**, and fetches
only files that carry its signature. This stops a workflow from building an
attachment that points at a URL or bucket of its choosing and making Tamtree
fetch it.

Without the key, returned files stay plain links under the item's
`json._files`, and steps can't read them as files.

1. Generate a key once:

    ```sh
    openssl rand -hex 32
    ```

2. Give it to the api and the workers.

    === "Docker Compose"

        Add it to the host's `deploy/docker/.env`. `scripts/deploy_remote.sh`
        never copies `.env`, so edit the host's copy:

        ```sh
        TAMTREE_BINARY_SOURCE_KEY=<the key>
        ```

        Then run `docker compose up -d --force-recreate tamtree`. The shared
        `x-app-env` block passes it to the api and the workers. To check that
        it arrived:

        ```sh
        docker compose exec tamtree python -c "import os; print(len(os.environ.get('TAMTREE_BINARY_SOURCE_KEY', '')))"
        ```

        It should print `64`.

    === "Kubernetes (Helm)"

        It's a secret, so keep it out of `values.yaml`. Add it to a Secret
        and pass that Secret through `extraEnvFrom`, the same way as other
        credentials ([Kubernetes](../choose-a-setup/kubernetes.md)).

3. Keep the same key from then on. A new key makes the attachments of runs
   still in progress unreadable, and those steps fail. Change it only when no
   run is waiting on a returned file. Finished runs aren't affected, because
   their files were already fetched or are no longer needed.

Two related settings, both 512 MiB by default:

| Setting | What it limits |
|---|---|
| `TAMTREE_EXTERNAL_BINARY_MAX_BYTES` | The largest returned file Tamtree fetches |
| `TAMTREE_S3_GET_MAX_BYTES` | The largest object an S3 **Get object** step downloads |

Both hold the whole file in the worker's memory while it's stored, so size the
worker for them.

To let users read returned files from S3 after their links expire, their
Tamtree must also be able to assume storage roles: add
`arn:aws:iam::*:role/tamtree-storage-*` to the AssumeRole policy (step 1, or
the broker role's policy).

## Roles in Tamtree's own account

A self-host may use a role in its own account. Hosted Tamtree refuses one, at
save, at Test and at call: such a role belongs to the operator, and one that
trusted Tamtree's principal without an External ID condition would give every
tenant its rights.

See [Environment variables](../../reference/env-vars.md) for both settings.

## Why it works this way

Tamtree's own policies, the user's and the broker's, never require an External
ID. Such a condition looks stricter, but it would break Test. Test calls
`AssumeRole` once without the External ID, to check that the customer's role
refuses Tamtree when it is missing. With the condition on Tamtree's side, AWS
would refuse that call before it reached the customer's role, and Test would
report a safe role even when the customer's trust policy has no External ID
condition.

## Next

- [Connecting to AWS with an AWS role](../../user-guide/workspace/credentials/aws-role.md) is what your users do next.
- [Environment variables](../../reference/env-vars.md) lists `TAMTREE_AWS_PRINCIPAL_ARN`, `TAMTREE_BINARY_SOURCE_KEY` and the related settings.
