# Publishing to Facebook and Instagram

Upload Reels to your Facebook Page and your Instagram account through one Meta app of your own and one token that never runs out.

!!! info "Before you start"
    For people who build workflows. You need a Facebook Page and an Instagram Professional account, and a privacy policy, terms of service and data deletion URL for your app (see [What you need first](index.md#what-you-need-first)). Read [Publishing videos](index.md) first. About 30 minutes.

## What it is

One **Meta** credential serves both platforms. It holds a *System User token*, made in your Meta Business settings, that never runs out, so there is no **Connect** button and nothing to renew.

- *Facebook — Upload reel* uploads a Reel to your Page as a **draft** by default, and you publish it in Meta Business Suite. <!-- docs-lint: quote -->
- Instagram's API has no drafts. *Instagram — Upload reel* uploads the video and waits until Instagram has processed it, with nothing visible yet. *Instagram — Publish reel* then makes it live. Put an [approval](../runs/approvals.md) between the two, so a person sees the video before it goes out. <!-- docs-lint: quote -->

Because the app only ever posts to a Page and an account that your own business owns, it needs no App Review from Meta.

Official docs: [Instagram API with Facebook Login](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login) · [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing)

!!! warning "Use Instagram API with Facebook Login"
    Meta has two Instagram APIs. Tamtree uses **Instagram API with Facebook Login**, which takes the video's bytes directly. The other one, *Instagram API with Instagram Login*, only takes a video at a public web address, which Tamtree does not give it.

## 1. Get your accounts ready

1. **A Meta Business portfolio** that owns your Facebook Page and Instagram account, or has partner access to them.
   Official docs: [Create a business portfolio](https://www.facebook.com/business/help/1710077379203657)
2. **An Instagram Professional account** (Business or Creator). Personal accounts can't post through the API.
   Official docs: [Set up a business account on Instagram](https://help.instagram.com/502981923235522)
3. **That Instagram account linked to your Facebook Page.**
   Official docs: [Connect a professional Instagram account and a Facebook Page](https://www.facebook.com/business/help/898752960195806)

## 2. Create the app

1. Go to <https://developers.facebook.com/apps/> and click **Create app**.
    - Use cases: **Manage everything on your Page**, and the Instagram use case for **Instagram API with Facebook Login**: pick the one that does *not* say "Instagram Login".
    - Link the app to your Business portfolio.

    Official docs: [Create an app with Meta](https://developers.facebook.com/docs/development/create-an-app/)

2. **App settings → Basic:** fill in the *Privacy Policy URL*, the *Terms of Service URL*, an app icon and a category. For *Data deletion*, give the URL of your page with instructions; Meta accepts that in place of a callback.
   Official docs: [Basic settings](https://developers.facebook.com/docs/development/create-an-app/app-dashboard/basic-settings/) · [Data deletion request callback](https://developers.facebook.com/docs/development/create-an-app/app-dashboard/data-deletion-callback/)
3. **Switch the app from Development to Live** with the toggle at the top. People and system users with a role on the app or its business portfolio get the permissions they need without App Review, and that is exactly your own setup.
   Official docs: [App modes](https://developers.facebook.com/docs/development/build-and-test/app-modes/) · [Access levels](https://developers.facebook.com/docs/graph-api/overview/access-levels/)

## 3. Make the token

1. **Add a system user:** *Business settings* → *Users* → *System users* → **Add**. Name it, for example `tamtree-uploader`, with the role **Admin**.
   Official docs: [Add system users to your business portfolio](https://www.facebook.com/business/help/503306463479099) · [System users](https://developers.facebook.com/docs/business-management-apis/system-users/)
2. **Assign assets** to that system user:
    - *Pages*: your Page, with **Full control** (or at least content creation)
    - *Instagram accounts*: your Instagram account
    - *Apps*: your app
3. **Generate new token:**
    - *App*: your app.
    - *Expiration*: **Never**. A token that ends after 60 days is the safer choice, but you would have to make a new one and paste it in each time.
    - *Permissions*: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish` and `business_management`.
    - Copy the token now. Meta shows it only once.

    Official docs: [Generate system user tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens) · [Reels publishing: permissions](https://developers.facebook.com/docs/video-api/guides/reels-publishing)

4. **Find your Page ID.** Open the [Graph API Explorer](https://developers.facebook.com/tools/explorer/), paste the token, and run `GET /me/accounts`. The `id` next to your Page is the Page ID.
   Official docs: [Graph API Explorer](https://developers.facebook.com/docs/graph-api/guides/explorer/)
5. **Optional:** check the permissions and *Expires: Never* in the [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/).

## 4. Save it in Tamtree

1. Open **Credentials** and add a credential. Give it a *Name* and pick the *Type* **Meta (Facebook Page & Instagram)**.
2. Paste the *System User token* and the *Facebook Page ID*.
3. Leave *Instagram account ID* empty: the steps find the Instagram account linked to the Page. Fill it in only to use a different linked account.
4. Click **Save credential**, then **Test**.

Each step trades the System User token for the Page's own token when it runs. Tamtree never stores the Page token.

## 5. Add the steps to a workflow

**Facebook — Upload reel** <!-- docs-lint: quote -->

| Field | What to put |
|---|---|
| *Description* | The Reel's caption. Hashtags are welcome. |
| *Title* | Optional. |
| *Video state* | *Draft (publish in Business Suite)*, *Published* or *Scheduled*. |
| *Publish at* | Only with *Scheduled*. A time with a time zone, such as `2026-10-10T09:00:00Z`. |
| *Video attachment* | Leave it empty to use the item's only video. |

The step waits while Meta processes the video, then finishes. The draft appears in **Meta Business Suite**; the step's `finish_url` takes you there.

**Instagram — Upload reel**, an approval, then **Instagram — Publish reel** <!-- docs-lint: quote -->

| Field | What to put |
|---|---|
| *Caption* | Up to 2,200 characters and 30 hashtags. |
| *Also show in the main feed* | On by default. |
| *Cover frame (ms)* | Optional. How far into the video, in milliseconds, to take the cover picture from. |
| *Video attachment* | Leave it empty to use the item's only video. |

*Instagram — Publish reel* has one field, *Container*, already set to the upload step's result. Leave it as it is. <!-- docs-lint: quote -->

## What to expect

- **Facebook Reels** must be MP4, 9:16, at least 540 × 960 (1080 × 1920 is best), 24 to 60 fps, and **3 to 90 seconds** long. A Page can publish 30 Reels through the API in 24 hours.
  Official docs: [Reels publishing guide](https://developers.facebook.com/docs/video-api/guides/reels-publishing)
- **Instagram** allows 100 posts through the API per account in 24 hours.
  Official docs: [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing)
- **Publish within about a day.** An uploaded Instagram video that is never published expires after about 24 hours, so don't leave the approval waiting longer.
- **No double posts.** The steps that make a video live never retry by themselves. If a step fails after a video went live, check the Page or account before running it again.

## Next

- [Set up YouTube](youtube.md)
- [Set up TikTok](tiktok.md)
