"""The credential types this plugin contributes — data, not code (D-G6).

**Bring your own app.** Every type here is the user's *own* developer app on the
platform, created by following the platform setup guide; Tamtree runs no app
review, verification or audit of its own. Where an unreviewed app is restricted
(an unverified Google project's uploads are forced private), the node lands the
video in that restricted state and says where to finish.

**Why `youtube_oauth` rather than the built-in `google_api`.** Both are OAuth2
against the same Google endpoints, and `google_api` would connect. But it ships
no defaults: the user would have to type the authorize URL *with*
`access_type=offline&prompt=consent` by hand — leave either off and Google
issues no refresh token, so the credential dies an hour after connecting with
nothing to say why. A named type carries those defaults, the exact scopes, and
a channel probe, and gives the node slot a name a person recognises.

**Defaulted fields are `required=False`.** The server fills a blank field with
its `default` on create (`credentials_api._with_field_defaults`), but the
new-credential form neither shows defaults nor lets Save through while a
`required` field is blank — so a required field with a default would make
every author retype a URL the plugin already knows.
"""

from typing import Final

from tamtree_plugin_sdk import CredentialFieldSpec, CredentialTypeSpec

__all__ = [
    "GRAPH_VERSION",
    "META_CREDENTIAL_TYPE",
    "TIKTOK_CREDENTIAL_TYPE",
    "YOUTUBE_CREDENTIAL_TYPE",
    "YOUTUBE_SCOPES",
]

#: `youtube.upload` to insert videos; `youtube.readonly` so the connection test
#: can name the channel the token belongs to.
YOUTUBE_SCOPES: Final = (
    "https://www.googleapis.com/auth/youtube.upload "
    "https://www.googleapis.com/auth/youtube.readonly"
)

YOUTUBE_CREDENTIAL_TYPE: Final = CredentialTypeSpec(
    type="youtube_oauth",
    display_name="YouTube",
    description=(
        "Your own Google Cloud OAuth client (type Web application), connected to "
        "the channel that receives uploads. Uploads from an unverified project are "
        "private until you make them public in YouTube Studio."
    ),
    auth_kind="oauth2",
    fields=[
        CredentialFieldSpec(name="client_id", label="Client ID", secret=False),
        CredentialFieldSpec(name="client_secret", label="Client secret", secret=True),
        # `access_type=offline` asks for a refresh token and `prompt=consent`
        # makes Google issue one again on a reconnect — without the second, a
        # user who connected once before gets an access token only. The core
        # keeps an authorize URL's own query string and appends its parameters.
        CredentialFieldSpec(
            name="authorize_url",
            label="Authorize URL",
            secret=False,
            required=False,
            default="https://accounts.google.com/o/oauth2/v2/auth?access_type=offline&prompt=consent",
        ),
        CredentialFieldSpec(
            name="token_url",
            label="Token URL",
            secret=False,
            required=False,
            default="https://oauth2.googleapis.com/token",
        ),
        CredentialFieldSpec(
            name="scopes",
            label="Scopes",
            secret=False,
            required=False,
            default=YOUTUBE_SCOPES,
        ),
        CredentialFieldSpec(
            name="test_url",
            label="Channel check URL",
            secret=False,
            required=False,
            default="https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
        ),
    ],
    test_url_field="test_url",
)


#: Pinned in one place, as the version the Reels and Instagram publishing
#: guides' own examples use. Meta retires a version about two years after its
#: successor ships; bumping this one constant is the whole migration.
GRAPH_VERSION: Final = "v25.0"

META_CREDENTIAL_TYPE: Final = CredentialTypeSpec(
    type="meta_system_user",
    display_name="Meta (Facebook Page & Instagram)",
    description=(
        "A System User token from your Meta Business settings (expiry: Never) plus "
        "your Facebook Page ID. The Instagram Professional account linked to that "
        "Page is found automatically."
    ),
    # `bearer` with the token under `token`: the shape the core's Test button
    # already knows how to send. No OAuth flow — the token is generated in
    # Business settings and never expires, so there is nothing to refresh.
    auth_kind="bearer",
    fields=[
        CredentialFieldSpec(name="token", label="System User token", secret=True),
        CredentialFieldSpec(
            name="page_id",
            label="Facebook Page ID",
            secret=False,
            placeholder="123456789012345",
        ),
        # Optional: the nodes look it up from the Page. Set it only to pin a
        # specific account when the lookup is not what you want.
        CredentialFieldSpec(
            name="ig_user_id",
            label="Instagram account ID (optional)",
            secret=False,
            required=False,
            placeholder="Found from the Page when left empty",
        ),
        CredentialFieldSpec(
            name="test_url",
            label="Token check URL",
            secret=False,
            required=False,
            default=f"https://graph.facebook.com/{GRAPH_VERSION}/me?fields=id,name",
        ),
    ],
    test_url_field="test_url",
)


TIKTOK_CREDENTIAL_TYPE: Final = CredentialTypeSpec(
    type="tiktok_oauth",
    display_name="TikTok",
    description=(
        "Your own TikTok developer app (Login Kit + Content Posting API), connected "
        "to the creator account. A Sandbox app with your account as a target user "
        "needs no review. Videos arrive in the creator's TikTok inbox to finish there."
    ),
    auth_kind="oauth2",
    # TikTok names the client id `client_key` in the authorize query and both
    # token forms (SDK 2.4.0). The stored field is still `client_id`.
    client_id_param="client_key",
    fields=[
        CredentialFieldSpec(name="client_id", label="Client key", secret=False),
        CredentialFieldSpec(name="client_secret", label="Client secret", secret=True),
        CredentialFieldSpec(
            name="authorize_url",
            label="Authorize URL",
            secret=False,
            required=False,
            default="https://www.tiktok.com/v2/auth/authorize/",
        ),
        CredentialFieldSpec(
            name="token_url",
            label="Token URL",
            secret=False,
            required=False,
            default="https://open.tiktokapis.com/v2/oauth/token/",
        ),
        # Comma-separated: TikTok's separator. The core sends scopes verbatim.
        CredentialFieldSpec(
            name="scopes",
            label="Scopes",
            secret=False,
            required=False,
            default="user.info.basic,video.upload",
        ),
        CredentialFieldSpec(
            name="test_url",
            label="Account check URL",
            secret=False,
            required=False,
            default="https://open.tiktokapis.com/v2/user/info/?fields=open_id,display_name",
        ),
    ],
    test_url_field="test_url",
)
