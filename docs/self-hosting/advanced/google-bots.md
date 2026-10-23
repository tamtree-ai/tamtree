# Google Sheets: Tamtree's Google bots

Let users connect Google Sheets by sharing a sheet with an email, with no key to download or paste.

!!! info "Before you start"
    For operators who run a Tamtree instance. If you use hosted Tamtree, skip this page: its operator has done it. You need a Google Cloud project you can create service accounts in, and the `gcloud` command-line tool. Users then follow [Work through a Google Sheet](../../user-guide/workflows/sheets-and-records.md). About 15 minutes.

## What it is

With this set up, the connection list offers **Google (Tamtree bot)**. When a workspace adds one, Tamtree creates a Google service account for that workspace, a bot, in a project you choose. The user shares their sheet with the bot's email, and that is all.

No key is ever made for a bot. Tamtree has one identity of its own, a service account in the same project, which is allowed to act as the bots. When a step needs to open a sheet, Tamtree asks Google for a token for that workspace's bot, valid for an hour.

```mermaid
flowchart LR
  T["Tamtree's own<br/>service account"]
  T -- "token for bot A" --> BA["Workspace A's bot"] --> SA["Sheets shared<br/>with bot A"]
  T -- "token for bot B" --> BB["Workspace B's bot"] --> SB["Sheets shared<br/>with bot B"]
```

Each bot's name is made from its workspace's id, and Tamtree checks that name before it asks for a token. A connection copied to another workspace, or edited, cannot use another workspace's bot.

## Set it up

1. Create a project for the bots, or choose one used for nothing else, and turn on the APIs Tamtree calls:

    ```sh
    gcloud projects create acme-tamtree-bots
    gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sheets.googleapis.com \
      --project acme-tamtree-bots
    ```

2. Create Tamtree's own service account and give it the two roles it needs on that project: one to create the bots, one to act as them.

    ```sh
    gcloud iam service-accounts create tamtree-platform --project acme-tamtree-bots
    for role in roles/iam.serviceAccountAdmin roles/iam.serviceAccountTokenCreator; do
      gcloud projects add-iam-policy-binding acme-tamtree-bots \
        --member serviceAccount:tamtree-platform@acme-tamtree-bots.iam.gserviceaccount.com \
        --role "$role"
    done
    ```

3. Make a key for Tamtree's own service account, and put the file where the API server and every worker can read it:

    ```sh
    gcloud iam service-accounts keys create tamtree-google.json \
      --iam-account tamtree-platform@acme-tamtree-bots.iam.gserviceaccount.com
    ```

4. Set two environment variables on the API server and on every worker, then restart them:

    | Variable | Value |
    |---|---|
    | `TAMTREE_GOOGLE_BOT_PROJECT` | The project id, e.g. `acme-tamtree-bots`. |
    | `GOOGLE_APPLICATION_CREDENTIALS` | The path of the key file from step 3. |

!!! warning
    The key from step 3 can act as every workspace's bot. Store it like any other secret of the instance, and never in a workspace connection.

## Check it worked

1. In a workspace, add a connection and choose **Google (Tamtree bot)**. Saving it creates the bot, and the connection shows the bot's email.
2. Choose **Test**. It should say "connected as" and the bot's email. A bot made seconds ago can take a minute before Google lets Tamtree use it.

## If something goes wrong

| What you see | What to do |
|---|---|
| **Google (Tamtree bot)** is not in the connection list | `TAMTREE_GOOGLE_BOT_PROJECT` is not set on the API server. |
| "this Tamtree instance has no Google bot set up" | `GOOGLE_APPLICATION_CREDENTIALS` is not set, or not on this server or worker. |
| "Google would not create this workspace's bot" | Tamtree's service account lacks Service Account Admin on the project, or the IAM API is off. |
| "Google would not let Tamtree act as this workspace's bot" | Wait a minute for a new bot. Otherwise Tamtree's service account lacks Service Account Token Creator, or the IAM Service Account Credentials API is off. |

Google limits how many service accounts a project holds, 100 by default. Ask Google for a higher quota before you have more workspaces than that.
