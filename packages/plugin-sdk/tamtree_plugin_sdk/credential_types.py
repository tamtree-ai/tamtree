"""§7 / §17.8 credential type specs — the one family that carries data, not code.

`CredentialTypeSpec` describes fields and an auth kind. There is no behaviour in
it, so it can travel either way: as an entry-point contribution from a code
package (`tamtree.credential_types`) or as a list on a template package. The
merge is the same either way, which is why both carriers are allowed (D-G6).

They live in the SDK rather than the server because a plugin that needs its own
credential shape — `pinecone_api_key`, say — must be able to declare one without
a core commit. The built-in set (`CREDENTIAL_TYPES`) and its LiteLLM glue stay
server-side: those are the shipped vocabulary, not the contract.

**Duplicate type names are refused at boot**, naming both contributors, rather
than last-write-wins. Note the deliberate asymmetry with knowledge sources, where
code wins a name clash: sources have a privilege ordering to appeal to — an
operator-installed plugin is the more deliberate act — and credential types do
not. Both carriers are equally authoritative, so ambiguity has to be an error. A
silently shadowed credential type would mean a user's secret landing in a
differently-shaped store than the form they filled in.
"""

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["CredentialFieldSpec", "CredentialTypeSpec"]


class CredentialFieldSpec(BaseModel):
    name: str
    label: str
    secret: bool = False
    required: bool = True
    placeholder: str | None = None
    #: Filled in on create when the user left the field blank — never on update,
    #: where an emptied field is a deliberate act. A `placeholder` only shows
    #: greyed-out text, so a vendor whose authorize/token URLs are fixed
    #: (LinkedIn, Google) would otherwise make every author retype them exactly
    #: or fail at connect time. A user-supplied value is never overwritten.
    default: str | None = None
    #: Tamtree writes this value, once, when the credential is created, and
    #: nobody may change it — an AWS ExternalId (§17.13) is the case: it is only
    #: worth anything if a customer cannot choose one that belongs to someone
    #: else. A value sent on create is refused, an update keeps the stored one,
    #: and the form shows it read-only rather than asking for it.
    generated: bool = False


class CredentialTypeSpec(BaseModel):
    """What a credential of this type asks the user for (§7).

    `extra="forbid"` so a typo in a contributed spec is refused at boot rather
    than silently dropping a field the author expected to be collected.
    """

    model_config = ConfigDict(extra="forbid")

    type: str
    display_name: str
    description: str
    icon: str | None = None
    auth_kind: str  # api_key | basic | bearer | oauth2
    fields: list[CredentialFieldSpec] = Field(default_factory=list)
    test_url_field: str | None = None  # optional field holding a probe URL
    #: The name an OAuth2 vendor gives the client identifier in the authorize
    #: query and the token-endpoint form — `client_id` everywhere the standard
    #: is followed. TikTok says `client_key`. Read only when `auth_kind` is
    #: `oauth2`; the stored field is still `client_id` either way, so only the
    #: wire name changes and no credential is migrated.
    client_id_param: str = Field(default="client_id", min_length=1)
