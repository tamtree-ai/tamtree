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

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tamtree_plugin_sdk.credential_setup import CredentialSetupStep

__all__ = ["CredentialFieldSpec", "CredentialTypeSpec"]

# The steps a spec without `setup` gets (`effective_setup`). Worded for the new
# form, where they read top to bottom; the edit page frames a create step as
# "replace the secret" in its own words, without knowing the type.
_DEFAULT_SECRET_STEP = (
    "secret",
    "Secret",
    "The part that proves it's you. It's encrypted on the way in and never shown "
    "again — to change it later you replace it.",
)
_DEFAULT_CONNECT_STEP = (
    "connect",
    "Connect your account",
    "Sign in with the service so Tamtree can act for you. If access is revoked or "
    "expires, reconnect here.",
)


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
    #: Not a secret, but shown masked once saved: an AWS Role ARN carries an
    #: account id. It is typed in the clear, setup providers see it, and the
    #: edit page shows `••••` plus its last four characters rather than the
    #: value. A `secret` field is always masked, and shows no characters.
    masked: bool = False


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
    #: §7 credential setup: the ordered steps that make a credential of this
    #: type usable (`credential_setup.py`). Leave unset for a plain form — the
    #: host derives the steps (`effective_setup`). Declared, every non-generated
    #: field belongs to exactly one step.
    setup: list[CredentialSetupStep] | None = None

    @model_validator(mode="after")
    def _setup_is_coherent(self) -> "CredentialTypeSpec":
        if self.setup is None:
            return self
        if not self.setup:
            raise ValueError(f"{self.type}: setup, when declared, has at least one step")
        ids = [step.id for step in self.setup]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.type}: setup step ids must be unique")
        stages = [step.stage for step in self.setup]
        if "setup" in stages and "create" in stages[stages.index("setup") :]:
            raise ValueError(f"{self.type}: every create step comes before every setup step")
        collectable = {field.name for field in self.fields if not field.generated}
        generated = {field.name for field in self.fields if field.generated}
        placed: list[str] = [name for step in self.setup for name in step.fields]
        # A field that stores a step's choice is collected by that choice.
        by_name = {field.name: field for field in self.fields}
        for step in self.setup:
            if step.choice is None or step.choice.field is None:
                continue
            chosen = by_name.get(step.choice.field)
            if chosen is None:
                raise ValueError(
                    f"{self.type}: step {step.id!r} stores its choice in unknown field "
                    f"{step.choice.field!r}"
                )
            if chosen.secret or chosen.generated or chosen.required:
                raise ValueError(
                    f"{self.type}: field {chosen.name!r} stores a setup choice, so it is "
                    "not secret, generated or required"
                )
            placed.append(chosen.name)
        for name in placed:
            if name in generated:
                raise ValueError(f"{self.type}: field {name!r} is generated; no step collects it")
            if name not in collectable:
                raise ValueError(f"{self.type}: a setup step names unknown field {name!r}")
        if len(set(placed)) != len(placed):
            raise ValueError(f"{self.type}: a field is collected by more than one setup step")
        if missing := sorted(collectable - set(placed)):
            raise ValueError(f"{self.type}: fields {missing} are in no setup step")
        if self.auth_kind != "oauth2" and any(s.action == "authorize" for s in self.setup):
            raise ValueError(f"{self.type}: only an oauth2 type has an authorize step")
        return self

    def effective_setup(self) -> list[CredentialSetupStep]:
        """The declared steps, or the ones every plain type gets: one create step
        with every field the user types, plus a sign-in step for OAuth."""
        if self.setup is not None:
            return list(self.setup)
        step_id, title, description = _DEFAULT_SECRET_STEP
        collected = [field.name for field in self.fields if not field.generated]
        steps = []
        if collected:
            steps.append(
                CredentialSetupStep(
                    id=step_id,
                    title=title,
                    description=description,
                    stage="create",
                    fields=collected,
                )
            )
        if self.auth_kind == "oauth2":
            step_id, title, description = _DEFAULT_CONNECT_STEP
            steps.append(
                CredentialSetupStep(
                    id=step_id, title=title, description=description, action="authorize"
                )
            )
        return steps
