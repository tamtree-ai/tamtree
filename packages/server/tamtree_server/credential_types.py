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
