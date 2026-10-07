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

Facebook/Instagram Reels and TikTok follow; see the planning folder
`changes/2026-09-27-tamshoot-social-share` in the planning repo.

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
- **Quota:** 100 uploads a day per Google Cloud project, reset at midnight
  Pacific time.
- **Large files:** the whole video is held in memory, and a step's default
  timeout is 120 s — raise the step timeout in Settings for long uploads.
