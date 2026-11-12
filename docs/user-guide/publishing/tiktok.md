# Publishing to TikTok

Send a workflow's video to a creator's TikTok inbox through a TikTok app of your own, ready to caption and post from the TikTok app.

!!! info "Before you start"
    For people who build workflows. You need the TikTok account that posts, a privacy policy and terms of service URL for your app, and your [Tamtree callback URL](index.md#what-you-need-first). Read [Publishing videos](index.md) first. About 20 minutes.

## What it is

The *TikTok — Upload to inbox* step uploads the video to the creator's TikTok **inbox**. TikTok then sends them a notification. They open it in the TikTok app, add the caption and post the video. Nothing is posted until they do. <!-- docs-lint: quote -->

Your app runs in TikTok's **Sandbox**, which works for up to 10 of your own accounts with no review from TikTok.

Official docs: [Content Posting API: Get started (Upload)](https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content)

## 1. Create the app

1. **Register as a developer** at <https://developers.tiktok.com/>, then *Manage apps* → **Connect an app**. Fill in:
    - the name, icon, category and description
    - your *Terms of Service URL* and *Privacy Policy URL*
    - the platform **Web**

    Official docs: [Register your app](https://developers.tiktok.com/doc/getting-started-create-an-app)

2. **Add Login Kit** and set its *Redirect URI* to your Tamtree callback URL. TikTok asks for an HTTPS address.

    ??? note "If TikTok won't take `http://localhost`"
        Run a tunnel, such as `cloudflared tunnel --url http://localhost:5173`, and use `https://<tunnel-host>/api/oauth/callback` as the redirect URI. Set `TAMTREE_PUBLIC_URL` to the tunnel's address while you connect.

    Official docs: [Login Kit overview](https://developers.tiktok.com/doc/login-kit-overview) · [Login Kit for Web](https://developers.tiktok.com/doc/login-kit-web)

3. **Add the Content Posting API.** You do *not* need to turn on *Direct Post*.
4. **Add the scopes** `user.info.basic` and `video.upload`.
   Official docs: [Scopes](https://developers.tiktok.com/doc/tiktok-api-scopes)
5. **Create a Sandbox** and add your TikTok account under **Target Users**. You can have up to 5 sandboxes, each with up to 10 accounts. Copy the sandbox's **Client key** and **Client secret**.
   Official docs: [Add a sandbox](https://developers.tiktok.com/doc/add-a-sandbox)

## 2. Connect it in Tamtree

1. Open **Credentials** and add a credential. Give it a *Name* and pick the *Type* **TikTok**.
2. Paste the *Client key* and *Client secret*. Leave **Advanced** alone: it holds TikTok's sign-in addresses and scopes, already filled in.
3. Click **Save & connect**, and sign in with an account you added as a target user.

## 3. Add the step to a workflow

Put **TikTok — Upload to inbox** after the step that makes the video, and pick your credential. Its one field, *Video attachment*, can stay empty to use the item's only video. <!-- docs-lint: quote -->

The step uploads the video, then waits until TikTok has delivered it to the inbox. The caption is written in the TikTok app, not in Tamtree.

## What to expect

- **The video must be** MP4 (best), MOV or WebM; 23 to 60 fps; 360 to 4,096 pixels on each side; up to 10 minutes.
  Official docs: [Media transfer guide](https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide)
- **At most 5 videos can wait** in a creator's inbox in 24 hours. Post or discard them in the TikTok app to make room.
- **Large videos go in parts.** Up to 64 MB uploads in one go; a larger video goes in 10 MB parts, and a part that fails is sent again.
- **Sign-ins renew themselves.** TikTok's sign-in lasts 24 hours and renews for up to a year. Each renewal replaces the old one, and Tamtree renews it for one step at a time, so steps running together can't lose it.
  Official docs: [Manage user access tokens](https://developers.tiktok.com/doc/oauth-user-access-token-management)
- **More than 10 accounts,** or posting straight to the profile without the inbox, needs TikTok's own review of your app, in TikTok's developer portal.
  Official docs: [App review guidelines](https://developers.tiktok.com/doc/app-review-guidelines) · [Direct Post: Get started](https://developers.tiktok.com/doc/content-posting-api-get-started)

## If it goes wrong

| What you see | What to do |
|---|---|
| *TikTok refused the credential* | Tamtree already tried renewing the sign-in. Reconnect the credential, and allow the `video.upload` permission when TikTok asks. |
| *This TikTok account already has 5 videos waiting in its inbox* | Post or discard them in the TikTok app, then run again. |
| *TikTok accepts MP4, MOV or WebM video* | Change the *Media* step's *Output format*, or the video you upload. |

## Next

- [Set up YouTube](youtube.md)
- [Set up Facebook and Instagram](meta.md)
