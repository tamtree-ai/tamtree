# Publishing videos

Upload a workflow's finished video straight to YouTube, Facebook, Instagram or TikTok, with no download and no manual upload.

- [YouTube](youtube.md): Upload Shorts and videos to your channel through your own Google Cloud app.
- [Facebook and Instagram](meta.md): Upload Reels to your Page and Instagram account with one Meta token.
- [TikTok](tiktok.md): Send videos to a creator's TikTok inbox through your own TikTok app.

!!! info "Before you start"
    For people who build workflows. The publishing steps come with the social plugin. The Docker image includes it; if you installed Tamtree with pip, install it with `pip install "tamtree-server[social]"` and restart Tamtree ([Installing plugins](../../self-hosting/index.md#add-one-of-tamtrees-own-plugins)). You need an account on each platform you publish to. Setting up one platform takes about 20 minutes.

## How it works

You bring your own app. On each platform you create a developer app of your own, then save its keys or token in Tamtree as a [credential](../workspace/credentials/index.md), once. From then on, a publishing step uploads the video with that credential every time the workflow runs.

```mermaid
flowchart LR
    M["Media step<br/>(renders the video)"] --> P["Publishing step"] -- "your own app's token" --> S["YouTube, Facebook,<br/>Instagram or TikTok"]
```

Tamtree does not put your app through any platform's review. An app nobody has reviewed is limited, so the video lands somewhere only you can see, and you finish the post on the platform:

| Platform | Step | Without a review, the video lands | You finish in |
|---|---|---|---|
| YouTube | *YouTube — Upload video* | private | YouTube Studio: set it to Public <!-- docs-lint: quote --> |
| Facebook | *Facebook — Upload reel* | as a draft (you can choose Published) | Meta Business Suite: publish the draft <!-- docs-lint: quote --> |
| Instagram | *Instagram — Upload reel*, then *Instagram — Publish reel* | live, once *Publish reel* runs | nowhere: put an [approval](../runs/approvals.md) between the two steps <!-- docs-lint: quote --> |
| TikTok | *TikTok — Upload to inbox* | in the creator's TikTok inbox | the TikTok app: open the notification and post <!-- docs-lint: quote --> |

Every step's output says where to finish: `finish_url` links to the place, and `finish_hint` says what to do there. You can pass both on, for example in a message to whoever posts the video.

Tamtree can stay on your own computer. All four platforms take the video's bytes directly, so the video never needs a public address. The only address a platform sees is the sign-in callback, and that only has to reach your own browser.

## What you need first

- **A privacy policy and terms of service URL** for your app. Meta and TikTok ask for both. Meta also asks for a page that says how to have your data deleted.
- **Your Tamtree callback URL**, for the platforms you connect with a **Connect** button (YouTube and TikTok): `{TAMTREE_PUBLIC_URL}/api/oauth/callback`. On your own computer that is `http://localhost:5173/api/oauth/callback`.

## A video format that works everywhere

MP4, H.264 video with AAC audio, **1080 × 1920 (9:16)**, 30 fps, **3 to 90 seconds**.

- Facebook sets the 90-second limit. YouTube Shorts allow up to 3 minutes, and TikTok up to 10.
- The *Media* step already renders 1080 × 1920 at 30 fps unless you change its *Width*, *Height* or *Frames per second*.

## What you save in Tamtree

| Platform | You paste into Tamtree | Tamtree never needs |
|---|---|---|
| YouTube | Client ID and Client secret, then **Connect** | your Google password |
| Facebook and Instagram | a System User token and your Page ID | the app secret |
| TikTok | Client key and Client secret, then **Connect** | your TikTok password |

Tamtree stores each of them encrypted, and records every time a step reads one. For YouTube and TikTok, the fields for web addresses and scopes are already filled in for you, under **Advanced** on the credential form.

## When a token runs out

YouTube and TikTok give out short-lived tokens. Tamtree renews a token before it runs out, and if the platform turns one down anyway, the step renews it once and tries again. You only need to reconnect when renewing fails too. That usually means a YouTube app still in *Testing* (its sign-in lasts 7 days), or a sign-in that was revoked on the platform. The Meta token never runs out.

## Next

- [Set up YouTube](youtube.md)
- [Set up Facebook and Instagram](meta.md)
- [Set up TikTok](tiktok.md)
