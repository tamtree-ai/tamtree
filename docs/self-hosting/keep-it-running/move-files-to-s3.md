# Moving stored files to S3

Move a running Tamtree server's stored files from its local volume to an AWS S3 bucket, without losing the files it already has.

!!! info "Before you start"
    For operators running Tamtree with Docker Compose on one server. You need an AWS account where you can create a bucket and an IAM policy, and shell access to the server. About 20 minutes. Tamtree is unavailable for about a minute while it restarts.

## What moves

Tamtree keeps two kinds of data. Records live in Postgres. Files live in the object store, which on a Compose server is a Docker volume mounted at `/data/objects`. The files include:

- what each step of a run produced, which the next step reads and the run view shows
- the copy of a workflow that a test run from the editor ran against
- the request that started a run from a trigger
- [assets](../../user-guide/runs/assets.md): files you upload or a workflow saves

After the move, all of these are read from and written to the bucket. Postgres is not affected.

## When to move

- You are about to run Tamtree on more than one machine. A local volume cannot serve several machines, and Tamtree refuses to start with one when `TAMTREE_MULTI_NODE=true`.
- You want the files off the server's disk, so the disk does not fill and a lost server does not take them with it.

A bucket is slower than a local disk for each file. In our test, one read or write to a bucket in the server's own region took about 30 ms, against less than 1 ms on the volume. Every step writes its output once, so a workflow made of many very quick steps takes longer. A workflow whose steps call an API or a model spends far more time there than on the bucket.

On Kubernetes there is nothing to move: the Helm chart always uses an `s3://` object store.

## Steps

Run the commands on the server, from `deploy/docker`, with the same compose files you started Tamtree with:

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
```

1. **Create the bucket.** Put it in the region closest to the server and leave **Block all public access** on. The examples below call it `my-tamtree-files` in `us-east-1`.

2. **Let Tamtree use the bucket.** Tamtree needs these four permissions, and nothing else on the bucket:

    ```json
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": "s3:ListBucket",
          "Resource": "arn:aws:s3:::my-tamtree-files"
        },
        {
          "Effect": "Allow",
          "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
          "Resource": "arn:aws:s3:::my-tamtree-files/*"
        }
      ]
    }
    ```

    Where the policy goes depends on the AWS identity the server has. The containers have one identity, shared by the object store, Cloud Functions and an S3 backup target.

    | The server | Attach the policy to |
    |---|---|
    | Has no AWS identity yet | A new IAM user. Create an access key for it and set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in `.env`. |
    | Has an IAM user's key in `.env` | That IAM user. |
    | Signs as a broker role, as in [Cloud Functions: Tamtree's AWS identity](../advanced/cloud-functions-setup.md) | The broker role. Leave `AWS_ACCESS_KEY_ID` out of `.env`. |
    | Runs on EC2 with an instance role | The instance role. |

    If you added a key to `.env`, restart Tamtree now so the next step can use it: `docker compose up -d --no-deps --wait tamtree`.

3. **Copy the existing files.** Tamtree keeps running on the volume while this runs. The copy uses Tamtree's own container, so it also proves the permissions from step 2. Set your bucket and region on the third line:

    ```sh
    docker compose exec -T tamtree python - <<'EOF'
    import os, boto3

    root, bucket, region = "/data/objects", "my-tamtree-files", "us-east-1"
    s3 = boto3.client("s3", region_name=region)
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    have = {obj["Key"] for page in pages for obj in page.get("Contents", [])}
    copied = 0
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            key = os.path.relpath(path, root)
            if name.endswith(".tmp") or key in have:
                continue
            s3.upload_file(path, bucket, key)
            copied += 1
    print(f"copied {copied}, already in the bucket {len(have)}")
    EOF
    ```

    A file's path under `/data/objects` becomes its name in the bucket, which is where Tamtree looks for it after the switch. The copy skips anything the bucket already holds, so it is safe to run again.

4. **Point Tamtree at the bucket.** Keep a copy of `.env`, then add two lines:

    ```sh
    cp -p .env .env.before-s3
    ```

    ```sh
    TAMTREE_OBJECT_STORE=s3://my-tamtree-files
    TAMTREE_S3_REGION=us-east-1
    ```

    Leave `TAMTREE_S3_ENDPOINT_URL` unset. Empty means AWS S3.

5. **Restart Tamtree.** Do this when no runs are in progress. A run that wrote a step's output to the volume after step 3 will not find it in the bucket.

    ```sh
    docker compose up -d --no-deps --wait tamtree
    ```

    `--no-deps` recreates only Tamtree. Postgres, Redis and Temporal keep running.

6. **Run the copy from step 3 once more.** It picks up anything written to the volume between the first copy and the restart. When nothing was, it prints `copied 0`.

## Check it worked

```sh
docker compose exec tamtree env | grep TAMTREE_OBJECT_STORE
#   TAMTREE_OBJECT_STORE=s3://my-tamtree-files
```

Then, in the app:

1. Open a run from before the move and select a step. Its output should still show.
2. Run a workflow. New objects appear in the bucket under `ws/`, one folder per workspace.

## If something goes wrong

| What you see | What to do |
|---|---|
| The copy stops with `AccessDenied` | The policy is missing a permission, names another bucket, or is attached to an identity the server does not use. Compare it with step 2. |
| The copy stops with `NoSuchBucket` | The bucket name on the third line of the script is wrong. |
| After the restart, runs fail or step outputs do not load | Check the bucket name and region in `.env`. When either is wrong every read and write fails, and `docker compose logs tamtree` shows the S3 error. |
| An older run shows no step output | Its files were not copied. Run the copy from step 3 again. |

To go back, restore `.env.before-s3` as `.env` and run the restart command from step 5. The volume was never changed, so Tamtree finds everything it had before the move. Files written after the move are only in the bucket.

## After the move

- **Backups.** The nightly backup covers files on the volume and does not cover a bucket. Turn on versioning for the bucket, or replicate it. See [Backup and restore](backup-restore.md).
- **The old volume.** It stays mounted and is no longer written to. Keep it until you are sure you will not go back.
- **Asset downloads.** By default a downloaded asset passes through Tamtree. Set `TAMTREE_ASSET_PRESIGN=true` to send the browser a short-lived link to the bucket instead. `TAMTREE_ASSET_URL_TTL_S` sets how long the link works, in seconds; the default is `300`.

## Other S3-compatible stores

MinIO, Cloudflare R2 and Google Cloud Storage work the same way, with one more setting: `TAMTREE_S3_ENDPOINT_URL`, the address of the service. [Object storage beyond one machine](../index.md#object-storage-beyond-one-machine) shows the bundled MinIO.
