# Publishing to YouTube

Upload a workflow's video to your YouTube channel through a Google Cloud app of your own.

!!! info "Before you start"
    For people who build workflows. You need the Google account that owns the channel, and your [Tamtree callback URL](index.md#what-you-need-first). Read [Publishing videos](index.md) first. About 20 minutes.

## What it is

The *YouTube — Upload video* step uploads a video to the channel of the Google account you connect. Google treats your app as *unverified*, because nobody has reviewed it. YouTube makes every video from an unverified app **private**, and you set it to Public in YouTube Studio. Lifting that limit needs Google's own audit of your app, which Tamtree does not do for you. <!-- docs-lint: quote -->

Official docs: [YouTube Data API: Getting started](https://developers.google.com/youtube/v3/getting-started)

## 1. Create the app in Google Cloud

1. **Create a Google Cloud project** at <https://console.cloud.google.com/>, for example `tamtree-uploads`.
   Official docs: [Creating and managing projects](https://cloud.google.com/resource-manager/docs/creating-managing-projects)
2. **Turn on YouTube Data API v3:** *APIs & Services* → *Library*, search for it, and click **Enable**.
   Official docs: [Enable and disable APIs](https://support.google.com/googleapi/answer/6158841)
3. **Google Auth Platform → Branding:** fill in the app name, a support email and a developer contact. An unverified app needs no logo and no domains.
   Official docs: [Manage OAuth app branding](https://support.google.com/cloud/answer/15549049) · [Configure the OAuth consent screen](https://developers.google.com/workspace/guides/configure-oauth-consent)
4. **Audience:** choose **External**, and add your Google account under **Test users**.
   Official docs: [Manage app audience](https://support.google.com/cloud/answer/15549945)
5. **Data access → Add or remove scopes:** add `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly`.
   Official docs: [videos.insert: authorization scopes](https://developers.google.com/youtube/v3/docs/videos/insert)
6. **Clients → Create client:**
    - *Application type*: **Web application**.
    - *Authorized redirect URIs*: your Tamtree callback URL. Google accepts `http://localhost:…`.
    - Copy the **Client ID** and the **Client secret**.

    Official docs: [Manage OAuth clients](https://support.google.com/cloud/answer/15549257) · [OAuth 2.0 for web server apps](https://developers.google.com/identity/protocols/oauth2/web-server)

7. **Audience → Publish app**, so the app moves to **In production**. Do **not** submit it for verification.

    !!! warning "Don't leave the app in Testing"
        While the app is in *Testing*, Google ends its sign-in after **7 days**, and the workflow stops uploading every week until you reconnect. An unverified app in production shows an "unverified app" warning when you sign in, and up to 100 people can use it, which is more than you need.

    Official docs: [Refresh token expiration](https://developers.google.com/identity/protocols/oauth2#expiration) · [Unverified apps](https://support.google.com/cloud/answer/7454865)

## 2. Connect it in Tamtree

1. Open **Credentials** and add a credential. Give it a *Name*, such as *My channel*, and pick the *Type* **YouTube**.
2. Paste the *Client ID* and *Client secret*. Leave **Advanced** alone: it holds Google's sign-in addresses and scopes, already filled in.
3. Click **Save & connect** and sign in with the Google account that owns the channel.
4. Google warns that the app is unverified. Click **Advanced**, then **Go to … (unsafe)**, then **Allow**. It is your own app.

Tamtree brings you back to your credentials. **Test** checks the connection by asking YouTube for the channel the credential uploads to.

To upload to more than one channel, add one credential per channel, and sign in with that channel's account when you connect.

## 3. Add the step to a workflow

Put **YouTube — Upload video** after the step that makes the video, such as *Media*, and pick your credential. <!-- docs-lint: quote -->

| Field | What to put |
|---|---|
| *Title* | Required. Up to 100 characters, with no `<` or `>`. |
| *Description*, *Tags* | Optional. Separate tags with commas, such as `cooking, quick recipes`. |
| *Category* | Optional. YouTube's category number; *People & Blogs* (22) when left empty. |
| *Visibility* | *Private*, *Unlisted* or *Public*. From an unverified app the video is private whatever you choose. |
| *Publish at* | Optional, and only with *Private*: the time YouTube makes the video public. Give a time zone, such as `2026-10-10T09:00:00+05:30`. |
| *Made for kids* | Required by YouTube: say whether the video is made for children. |
| *Contains realistic AI-generated content* | Turn it on when the video shows realistic people, places or events made with AI. |
| *Video attachment* | Leave it empty to use the item's only video. |

Official docs: [Made for kids](https://support.google.com/youtube/answer/9528076) · [Disclosing AI-generated content](https://support.google.com/youtube/answer/14328491)

## What to expect

- **Private until you change it.** Open the step's `finish_url` to edit the video in YouTube Studio, and set it to Public there.
- **Shorts are YouTube's choice.** A video up to 3 minutes long that is vertical or square becomes a Short. There is no setting for it.
  Official docs: [Get started creating YouTube Shorts](https://support.google.com/youtube/answer/10059070)
- **A dropped connection doesn't start over.** The step picks the upload up where YouTube says it stopped. If the upload still fails after some of the video was sent, the step does not retry by itself, so a retry can't upload the same video twice. Check YouTube Studio before running it again.
- **Quota:** 100 uploads a day for each Google Cloud project, reset at midnight Pacific time.
  Official docs: [Quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)
- **Long uploads:** a step stops after 120 seconds by default. For large videos, raise the step timeout in **Settings**.

## If it goes wrong

| What you see | What to do |
|---|---|
| *YouTube rejected the credential's token* | Tamtree already tried renewing the sign-in. Reconnect the credential. If it happens every week, the app is still in *Testing*: do [step 1.7](#1-create-the-app-in-google-cloud). |
| *YouTube's daily upload limit is used up* | Wait until midnight Pacific time. |
| *The connected Google account has no YouTube channel* | Create a channel for that account, or reconnect with the account that owns the channel. |

## Next

- [Set up Facebook and Instagram](meta.md)
- [Set up TikTok](tiktok.md)
