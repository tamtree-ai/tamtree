# Credentials

Save the logins and API keys your workflows and agents use to reach other services, test them, and replace them safely.

!!! info "Before you start"
    For people who build workflows. Adding credentials needs the editor [role](../../../get-started/key-ideas.md#member-and-role). You need the key, token or login from the other service. Takes about 5 minutes.

## What it is

A [credential](../../../get-started/key-ideas.md#credential) is a saved login or key for another service, such as Slack, GitHub or a database. Workflow steps, [MCP servers](../../agents-and-ai/tools-and-mcp.md), skills imported from a private Git repository, and [Cloud Function](../../your-code/index.md) steps that call your own code all use credentials to sign in.

Tamtree stores the secret part encrypted, and never shows it again after you save it. The credential's page says *At rest: Encrypted* and *Readable: Write-only*. To change a secret, you replace it.

The app lists credentials on the **Credentials** page.

## Add a credential

1. Open **Credentials** and add a new credential (**Add your first credential** when the list is empty).
2. Under *Identity*, give it a *Name*, such as *Acme Slack*, and pick its *Type*.
3. Under *Secret*, fill in the fields for that type (see below).
4. Click **Save credential**. For an OAuth type the button is **Save & connect**: Tamtree sends you to the other service to sign in, then brings you back.
5. Test it: on the Credentials list, use the credential's **Test** action, or **Test connection** on its page. Both run the same check.

## Types

| Type | What you fill in |
|---|---|
| API key | *API key*, the *Header name* it goes in (such as `Authorization`), and an optional *Test URL* |
| Bearer token | *Token*, and an optional *Test URL* |
| Basic auth | *Username* and *Password*, and an optional *Test URL* |
| OAuth2 | *Client ID*, *Client secret*, *Authorize URL*, *Token URL*, *Scopes* (such as `read write`) and an optional *Userinfo URL* |
| Webhook signing secret | *Signing secret*, used to [check who is calling a webhook](../../starting/triggers.md#check-who-is-calling-a-webhook) |
| AWS access keys | *AWS access key ID*, *AWS secret access key*, and optionally *AWS session token* and *AWS region*; see [Connecting with AWS access keys](../../your-code/aws-access-keys.md) |
| AWS role | *Role ARN* and a *Default region*. Tamtree generates the *External ID*. Used by Cloud Function steps and Bedrock models. See [Connecting to AWS with an AWS role](aws-role.md). |
| HTTPS function | *Endpoint URL*, *Signing secret*, an optional *Bearer token*, and whether to *Require signed callbacks*, for Cloud Function steps that call an HTTPS endpoint |
| Service types | Ready-made types for *Slack API*, *GitHub API*, *Telegram bot*, *Notion integration*, *Google API*, *AWS S3 (and S3-compatible)* and *Postgres*. Pick the one for your service, such as *Slack API* for Slack; the fields it needs appear once you pick it. |

Plugins can add more types, such as *YouTube*, *TikTok* and *Meta (Facebook Page & Instagram)*, which come with the social plugin; see [Publishing videos](../../publishing/index.md). When a type fills in fields for you, such as a service's sign-in addresses, they sit under **Advanced** on the form and can stay as they are. A credential's type cannot change; to sign in a different way, add a new credential.

## How Tamtree signs in to AWS

Cloud Function steps and Bedrock models reach your AWS account in one of three ways. Pick one and follow its setup page.

<div class="grid cards" markdown>

- **AWS role** (recommended)

    A credential with a role ARN and nothing secret. One connection serves Cloud Function steps and Bedrock models.

    [Connecting to AWS with an AWS role](aws-role.md)

- **AWS access keys**

    A credential with an IAM user's key and secret. Used by Cloud Function steps only.

    [Calling an AWS Lambda function with AWS access keys](../../your-code/aws-access-keys.md)

- **Access keys on a Bedrock model**

    An IAM user's key, saved on one model profile instead of on this page. Used by that model only.

    [Bedrock with access keys](../../models/bedrock-access-keys.md)

</div>

## The Credentials page

The tabs are *All*, *Needs attention*, *Connected* and *API keys* (your saved credentials of the *API key* type, not Tamtree's own API keys, which are in [Settings](../settings.md#api-keys)). Filter by *Type* or *Status*:

| Status | Meaning |
|---|---|
| Connected | Saved and signed in. |
| Not connected | An OAuth credential that has not signed in yet. Click **Connect**. |
| Reconnect required | An OAuth sign-in that has expired or been revoked. Click **Reconnect**. |
| No secret stored | The secret was never saved. Edit the credential and fill it in. |

The *Health* column shows *Working*, or the error from the last test.

## Replace a secret

On the Credentials list, use the credential's **Edit** action. Leave the *Secret* section empty to keep the current secret, or fill it in to replace it, then click **Save changes** and **Test connection**.

Replacing a secret keeps everything working: every workflow and MCP server that uses the credential carries on, now with the new secret. Change the secret this way instead of deleting the credential and adding a new one. For an OAuth credential there is no secret to paste: use **Reconnect** to sign in again.

## Remove a credential

Use the credential's **Remove** action, then **Remove** again to confirm. The secret is destroyed and cannot be recovered.

If MCP servers or skills still use the credential, Tamtree says *Can't delete "X" yet* and lists them. You can still **Delete anyway**, but those servers and skills then stop working until you give them another credential, so replace the secret instead if you can. Workflows are not part of this check: a step that uses a removed credential fails the next time it runs.

## Next

- [Tools and MCP servers](../../agents-and-ai/tools-and-mcp.md) shows how a server uses a credential.
- [Members and access](../members-and-access.md) covers who can see and change credentials.
