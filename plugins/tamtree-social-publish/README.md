# tamtree-social-publish

Upload a workflow's rendered video straight to social platforms — no download,
no manual upload. **Bring your own tokens:** each credential is your own
developer app on the platform; Tamtree runs no platform review of its own.
Where an unreviewed app is restricted, the video lands private, as a draft or in
an inbox, and the node's output (`finish_url`, `finish_hint`) says where to
finish.

```
pip install tamtree-server[social]
```

| Platform | Node | Credential | Lands as |
|---|---|---|---|
| YouTube (Shorts) | `youtube.upload_video` | `youtube_oauth` | private (unverified project), finish in YouTube Studio |
| Facebook Reels | `facebook.upload_reel` | `meta_system_user` | draft by default, publish in Meta Business Suite |
| Instagram Reels | `instagram.upload_reel` → `instagram.publish_reel` | `meta_system_user` | live once published — put an approval step between the two |
| TikTok | `tiktok.upload_to_inbox` | `tiktok_oauth` | the creator's TikTok inbox, posted from the app |

Step-by-step app and token setup for each platform lives in the planning repo:
`changes/2026-09-27-tamshoot-social-share/02-platform-setup-guide.md`.

## YouTube

1. Create the app: a Google Cloud project with **YouTube Data API v3**, an OAuth
   client of type **Web application** whose redirect URI is
   `{TAMTREE_PUBLIC_URL}/api/oauth/callback`, and the app **published to
   production** (unverified is fine). Left in *Testing*, Google expires the
   refresh token after 7 days.
2. In Tamtree: **Credentials → New → YouTube**, paste the client ID and secret
   (the URLs and scopes are prefilled), **Connect**, and sign in with the
   account that owns the channel.
3. In a flow: `Media` (vertical render) → **YouTube — Upload video**. Leave
   *Video attachment* empty to use the item's only video.

**Behaviour worth knowing**

- **Resumable upload.** The node resumes from Google's own byte offset after a
  dropped connection or a 5xx, inside the step. Once bytes have been sent, a
  failure it cannot resolve is *not* retryable, so a step retry cannot upload
  the same video twice — check YouTube Studio before running again.
- **Shorts** are YouTube's decision: up to 3 minutes and vertical or square.
  The API has no flag for it.
- **Expired tokens.** The core refreshes a token that is due before the step
  gets it; if YouTube refuses one anyway (401), the node refreshes once and
  retries (SDK 2.5.0). Only a refusal that survives the refresh asks for a
  reconnect — typically a testing-mode app's 7-day refresh token.
- **Quota:** 100 uploads a day per Google Cloud project, reset at midnight
  Pacific time.
- **Large files:** the whole video is held in memory, and a step's default
  timeout is 120 s — raise the step timeout in Settings for long uploads.

## Facebook and Instagram (one Meta credential)

1. Create a Business app, put it in **Live** mode, and generate a **System User
   token** (expiry: Never) with `pages_show_list`, `pages_read_engagement`,
   `pages_manage_posts`, `instagram_basic`, `instagram_content_publish`,
   `business_management`.
2. In Tamtree: **Credentials → New → Meta (Facebook Page & Instagram)** — the
   token and your Page ID. The Instagram Professional account linked to the
   Page is found automatically.

**Behaviour worth knowing**

- Each step swaps the System User token for the Page token with one lookup;
  the Page token is never stored.
- **Facebook** lands a *draft* Reel by default and waits while Meta processes
  it. Reels must be 3–90 s, 9:16.
- **Instagram has no drafts.** `Instagram — Upload reel` uploads and waits for
  processing (nothing is visible); `Instagram — Publish reel` makes it live and
  is never retried. Publish within about 24 hours — containers expire.
- The finish/publish calls never repeat; a failure after any video in a step
  went live is non-retryable.

## TikTok

1. In the TikTok developer portal: an app with **Login Kit** (HTTPS redirect URI)
   and the **Content Posting API**, scopes `user.info.basic,video.upload`, and a
   **Sandbox** with your account as a target user — no review needed.
2. In Tamtree: **Credentials → New → TikTok**, the client key and secret,
   **Connect**.
3. `TikTok — Upload to inbox` sends the video to the creator's inbox; they add
   the caption and post it in the TikTok app.

**Behaviour worth knowing**

- At most **5 videos may wait** in a creator's inbox per 24 hours.
- TikTok rotates its refresh token on every refresh; the core serializes
  refreshes per credential (SDK 2.4.0), so parallel steps cannot lose it. A
  token TikTok refuses (`access_token_invalid`) is refreshed once and the call
  retried (SDK 2.5.0); a missing `video.upload` scope is not — reconnect.
- Up to 64 MB uploads as one chunk; larger files go in 10 MB chunks, and a
  failed chunk is re-sent.
