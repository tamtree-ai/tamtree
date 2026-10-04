# Credentials

Save the logins and API keys your workflows and agents use to reach other services, test them, and replace them safely.

!!! info "Before you start"
    For people who build workflows. Adding credentials needs the editor [role](../../get-started/key-ideas.md#member-and-role). You need the key, token or login from the other service. Takes about 5 minutes.

## What it is

A [credential](../../get-started/key-ideas.md#credential) is a saved login or key for another service, such as Slack, GitHub or a database. Steps, MCP servers, skills imports and Cloud Function connections use credentials to sign in.

Tamtree stores the secret part encrypted, and never shows it again after you save it. The credential's page says *At rest: Encrypted* and *Readable: Write-only*. To change a secret, you replace it.

The app lists credentials on the **Credentials** page.

## Add a credential

1. Open **Credentials** and add a new credential (**Add your first credential** when the list is empty).
2. Under *Identity*, give it a *Name*, such as *Acme Slack*, and pick its *Type*.
3. Under *Secret*, fill in the fields for that type (see below).
4. Click **Save credential**. For an OAuth type the button is **Save & connect**: Tamtree sends you to the other service to sign in, then brings you back.
5. Click **Test** to check it works.

## Types

| Type | What you fill in |
|---|---|
| API key | *API key*, the *Header name* it goes in (such as `Authorization`), and an optional *Test URL* |
| Bearer token | *Token*, and an optional *Test URL* |
| Basic auth | *Username* and *Password*, and an optional *Test URL* |
| OAuth2 | *Client ID*, *Client secret*, *Authorize URL*, *Token URL*, *Scopes* (such as `read write`) and an optional *Userinfo URL* |
| Webhook signing secret | *Signing secret*, used to [check who is calling a webhook](../starting/triggers.md#check-who-is-calling-a-webhook) |
| AWS access keys | *AWS access key ID*, *AWS secret access key*, and optionally *AWS session token* and *AWS region*; see [Connecting with AWS access keys](../your-code/aws-access-keys.md) |
| AWS role | *Role ARN* and a *Default region*. Tamtree generates the *External ID*. See [Connecting with an AWS role](../your-code/aws-role.md). |
| HTTPS function | *Endpoint URL*, *Signing secret*, an optional *Bearer token*, and whether to *Require signed callbacks*, for Cloud Function steps that call an HTTPS endpoint |
| Service types | Ready-made types for *Slack API*, *GitHub API*, *Telegram bot*, *Notion integration*, *Google API*, *AWS S3 (and S3-compatible)* and *Postgres* |

Plugins can add more types. A credential's type cannot change; to sign in a different way, add a new credential.

## The Credentials page

The tabs are *All*, *Needs attention*, *Connected* and *API keys*. Filter by *Type* or *Status*:

| Status | Meaning |
|---|---|
| Connected | Saved and signed in. |
| Not connected | An OAuth credential that has not signed in yet. Click **Connect**. |
| Reconnect required | An OAuth sign-in that has expired or been revoked. Click **Reconnect**. |
| No secret stored | Saved without its secret. |

The *Health* column shows *Working*, or the error from the last test.

## Replace a secret

Open the credential and click to edit it. Leave the *Secret* section empty to keep the current secret, or fill it in to replace it, then click **Save changes** and **Test connection**.

Replacing a secret keeps everything working: every workflow and MCP server that uses the credential carries on, now with the new secret. Change the secret this way instead of deleting the credential and adding a new one.

## Remove a credential

Click **Remove** and confirm. The secret is destroyed and cannot be recovered.

If MCP servers or skills still use the credential, Tamtree says *Can't delete "X" yet* and lists them. You can still **Delete anyway**, but those servers and skills then stop working until you give them another credential. Replacing the secret is usually what you want.

## Next

- [Tools and MCP servers](../agents-and-ai/tools-and-mcp.md) shows how a server uses a credential.
- [Members and access](members-and-access.md) covers who can see and change credentials.
