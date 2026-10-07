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
"""

from typing import Final

from tamtree_plugin_sdk import CredentialFieldSpec, CredentialTypeSpec

__all__ = ["YOUTUBE_CREDENTIAL_TYPE", "YOUTUBE_SCOPES"]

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
            default="https://accounts.google.com/o/oauth2/v2/auth?access_type=offline&prompt=consent",
        ),
        CredentialFieldSpec(
            name="token_url",
            label="Token URL",
            secret=False,
            default="https://oauth2.googleapis.com/token",
        ),
        CredentialFieldSpec(
            name="scopes",
            label="Scopes",
            secret=False,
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
