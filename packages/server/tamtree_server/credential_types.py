"""§7 credential types — the editor-facing registry for `/api/credentials`."""

from pydantic import BaseModel, Field

__all__ = ["CREDENTIAL_TYPES", "CredentialFieldSpec", "CredentialTypeSpec"]


class CredentialFieldSpec(BaseModel):
    name: str
    label: str
    secret: bool = False
    required: bool = True
    placeholder: str | None = None


class CredentialTypeSpec(BaseModel):
    type: str
    display_name: str
    description: str
    icon: str | None = None
    auth_kind: str  # api_key | basic | bearer | oauth2
    fields: list[CredentialFieldSpec] = Field(default_factory=list)
    test_url_field: str | None = None  # optional field holding a probe URL


CREDENTIAL_TYPES: dict[str, CredentialTypeSpec] = {
    "api_key": CredentialTypeSpec(
        type="api_key",
        display_name="API key",
        description="A secret token sent as a header or query parameter.",
        auth_kind="api_key",
        fields=[
            CredentialFieldSpec(name="api_key", label="API key", secret=True),
            CredentialFieldSpec(
                name="header_name",
                label="Header name",
                secret=False,
                required=False,
                placeholder="Authorization",
            ),
            CredentialFieldSpec(
                name="test_url",
                label="Test URL (optional)",
                secret=False,
                required=False,
                placeholder="https://api.example.com/health",
            ),
        ],
        test_url_field="test_url",
    ),
    "basic_auth": CredentialTypeSpec(
        type="basic_auth",
        display_name="Basic auth",
        description="Username and password for HTTP basic authentication.",
        auth_kind="basic",
        fields=[
            CredentialFieldSpec(name="username", label="Username", secret=False),
            CredentialFieldSpec(name="password", label="Password", secret=True),
            CredentialFieldSpec(
                name="test_url",
                label="Test URL (optional)",
                secret=False,
                required=False,
            ),
        ],
        test_url_field="test_url",
    ),
    "bearer": CredentialTypeSpec(
        type="bearer",
        display_name="Bearer token",
        description="A bearer token sent in the Authorization header.",
        auth_kind="bearer",
        fields=[
            CredentialFieldSpec(name="token", label="Token", secret=True),
            CredentialFieldSpec(
                name="test_url",
                label="Test URL (optional)",
                secret=False,
                required=False,
            ),
        ],
        test_url_field="test_url",
    ),
    "oauth2": CredentialTypeSpec(
        type="oauth2",
        display_name="OAuth2",
        description="Connect via OAuth 2.0 authorization code flow with managed redirect.",
        auth_kind="oauth2",
        fields=[
            CredentialFieldSpec(name="client_id", label="Client ID", secret=False),
            CredentialFieldSpec(name="client_secret", label="Client secret", secret=True),
            CredentialFieldSpec(name="authorize_url", label="Authorize URL", secret=False),
            CredentialFieldSpec(name="token_url", label="Token URL", secret=False),
            CredentialFieldSpec(
                name="scopes",
                label="Scopes",
                secret=False,
                required=False,
                placeholder="read write",
            ),
            CredentialFieldSpec(
                name="test_url",
                label="Userinfo URL (optional)",
                secret=False,
                required=False,
                placeholder="https://api.example.com/user",
            ),
        ],
        test_url_field="test_url",
    ),
}

_CONNECTOR_TYPES: dict[str, CredentialTypeSpec] = {
    "slack_api": CredentialTypeSpec(
        type="slack_api",
        display_name="Slack API",
        description="Bot or user OAuth token for the Slack Web API.",
        auth_kind="bearer",
        fields=[CredentialFieldSpec(name="token", label="Token", secret=True)],
    ),
    "github_api": CredentialTypeSpec(
        type="github_api",
        display_name="GitHub API",
        description="Personal access token or OAuth token for GitHub REST API.",
        auth_kind="bearer",
        fields=[CredentialFieldSpec(name="token", label="Token", secret=True)],
    ),
    "telegram_bot": CredentialTypeSpec(
        type="telegram_bot",
        display_name="Telegram bot",
        description="Bot token from BotFather.",
        auth_kind="bearer",
        fields=[CredentialFieldSpec(name="token", label="Bot token", secret=True)],
    ),
    "notion_api": CredentialTypeSpec(
        type="notion_api",
        display_name="Notion integration",
        description="Internal integration secret for the Notion API.",
        auth_kind="bearer",
        fields=[CredentialFieldSpec(name="token", label="Integration secret", secret=True)],
    ),
    "google_api": CredentialTypeSpec(
        type="google_api",
        display_name="Google API",
        description="OAuth2 access to Google APIs (Gmail, Sheets, …).",
        auth_kind="oauth2",
        fields=[
            CredentialFieldSpec(name="client_id", label="Client ID", secret=False),
            CredentialFieldSpec(name="client_secret", label="Client secret", secret=True),
            CredentialFieldSpec(
                name="authorize_url",
                label="Authorize URL",
                secret=False,
                placeholder="https://accounts.google.com/o/oauth2/v2/auth",
            ),
            CredentialFieldSpec(
                name="token_url",
                label="Token URL",
                secret=False,
                placeholder="https://oauth2.googleapis.com/token",
            ),
            CredentialFieldSpec(
                name="scopes",
                label="Scopes",
                secret=False,
                required=False,
                placeholder="https://www.googleapis.com/auth/spreadsheets",
            ),
        ],
    ),
    "aws_s3": CredentialTypeSpec(
        type="aws_s3",
        display_name="AWS S3",
        description="Access key pair for S3 object storage.",
        auth_kind="api_key",
        fields=[
            CredentialFieldSpec(name="access_key_id", label="Access key ID", secret=False),
            CredentialFieldSpec(name="secret_access_key", label="Secret access key", secret=True),
            CredentialFieldSpec(
                name="region",
                label="Region",
                secret=False,
                required=False,
                placeholder="us-east-1",
            ),
        ],
    ),
    "postgres": CredentialTypeSpec(
        type="postgres",
        display_name="Postgres",
        description="Database connection for read-only SELECT queries.",
        auth_kind="basic",
        fields=[
            CredentialFieldSpec(name="host", label="Host", secret=False),
            CredentialFieldSpec(name="port", label="Port", secret=False, required=False),
            CredentialFieldSpec(name="database", label="Database", secret=False),
            CredentialFieldSpec(name="username", label="Username", secret=False),
            CredentialFieldSpec(name="password", label="Password", secret=True),
        ],
    ),
}

CREDENTIAL_TYPES.update(_CONNECTOR_TYPES)
