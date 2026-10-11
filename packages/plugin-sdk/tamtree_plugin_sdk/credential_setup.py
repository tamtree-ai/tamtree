"""§7 / §17.8 credential setup — a credential type's setup, declared as steps.

Some credentials are not one form. An AWS role is a handshake: save it so
Tamtree can generate an External ID, create the role in AWS trusting that id,
bring the Role ARN back, then test. OAuth is the same shape — save, then sign in
with the provider. `CredentialTypeSpec.setup` says this as **data**: ordered
`CredentialSetupStep`s, each collecting some of the spec's fields, showing some
guidance, and perhaps carrying one action. One generic UI renders every type's
steps, so no page in the product branches on a credential type.

**Two stages, and the save is the boundary between them.** `create` steps render
on the new-credential form, before the credential exists; `setup` steps render
after it is saved — which is what lets a step show a value only the saved
credential has (a generated External ID).

**Guidance is a closed vocabulary.** A step's `blocks` — and whatever a
`CredentialSetupProvider` computes for it — are `SetupBlock`s: text, a copyable
value, a command with declared placeholders, an `https:` link, a download, a
notice, a "where to find it" how-to. Never HTML or markdown: the renderer knows
no credential type, and no contributed provider can put markup on the page.

**A provider is code; the steps are not.** Both carriers of a credential type
(§17.8: a template package, or `tamtree.credential_types`) can declare steps and
static blocks. Content that must be computed — a CloudFormation quick-create
link, a CLI command naming this connection's role — comes from a provider
registered under `tamtree.credential_setup`. A provider is handed only the
credential's **non-secret** fields, because everything it returns is shown in a
browser.
"""

from collections.abc import Mapping
from typing import Annotated, ClassVar, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

__all__ = [
    "CommandBlock",
    "CredentialSetupProvider",
    "CredentialSetupStep",
    "DownloadBlock",
    "HowtoBlock",
    "HowtoItem",
    "LinkBlock",
    "NoticeBlock",
    "SetupBlock",
    "SetupChoice",
    "SetupChoiceOption",
    "SetupContext",
    "TextBlock",
    "ValueBlock",
]

#: A download is a template or a config file, not a payload: anything larger
#: belongs behind a `LinkBlock` to where it is published.
DOWNLOAD_MAX_BYTES = 256 * 1024


class _Block(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _placeholders_appear(value: str, placeholders: list[str]) -> None:
    missing = [name for name in placeholders if name not in value]
    if missing:
        raise ValueError(f"placeholders {missing} do not appear in the command")


class TextBlock(_Block):
    """A paragraph. Plain text; a `` `span` `` renders as inline code."""

    kind: Literal["text"] = "text"
    body: str = Field(min_length=1)


class ValueBlock(_Block):
    """A labelled value the user carries elsewhere — an External ID, a principal."""

    kind: Literal["value"] = "value"
    label: str
    value: str
    copyable: bool = True


class CommandBlock(_Block):
    """A command to run, copyable. `placeholders` name the parts the user must
    replace (`<region>`, `<profile>`); the UI highlights them and says so, so a
    command is never copied with a placeholder still in it unnoticed."""

    kind: Literal["command"] = "command"
    label: str
    value: str = Field(min_length=1)
    placeholders: list[str] = Field(default_factory=list)
    note: str | None = None

    @model_validator(mode="after")
    def _declared_placeholders_appear(self) -> "CommandBlock":
        _placeholders_appear(self.value, self.placeholders)
        return self


class LinkBlock(_Block):
    """A button that opens `url` in a new tab. `https:` only: a `javascript:` or
    `data:` URL from a contributed provider would be script on Tamtree's page."""

    kind: Literal["link"] = "link"
    label: str
    url: str
    primary: bool = False

    @field_validator("url")
    @classmethod
    def _https_only(cls, url: str) -> str:
        if not url.startswith("https://"):
            raise ValueError("a setup link must be an https:// URL")
        return url


class DownloadBlock(_Block):
    """A file the browser saves — a CloudFormation template, a config file."""

    kind: Literal["download"] = "download"
    label: str
    filename: str = Field(pattern=r"^[A-Za-z0-9._-]+$")
    body: str
    media_type: str = "text/plain"

    @field_validator("body")
    @classmethod
    def _bounded(cls, body: str) -> str:
        if len(body.encode()) > DOWNLOAD_MAX_BYTES:
            raise ValueError(f"a setup download is limited to {DOWNLOAD_MAX_BYTES} bytes")
        return body


class NoticeBlock(_Block):
    kind: Literal["notice"] = "notice"
    tone: Literal["info", "warn", "error"] = "info"
    title: str
    body: str = ""


class HowtoItem(BaseModel):
    """One way to find a value: where to click, or a command that prints it."""

    model_config = ConfigDict(extra="forbid")

    title: str
    body: str
    command: str | None = None
    placeholders: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _declared_placeholders_appear(self) -> "HowtoItem":
        if self.placeholders and self.command is None:
            raise ValueError("placeholders need a command to appear in")
        _placeholders_appear(self.command or "", self.placeholders)
        return self


class HowtoBlock(_Block):
    """ "Where to find …" — the ways to get a value the step asks for."""

    kind: Literal["howto"] = "howto"
    title: str
    items: list[HowtoItem] = Field(min_length=1)


SetupBlock = Annotated[
    TextBlock | ValueBlock | CommandBlock | LinkBlock | DownloadBlock | NoticeBlock | HowtoBlock,
    Field(discriminator="kind"),
]


class SetupChoiceOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    label: str
    description: str = ""


class SetupChoice(BaseModel):
    """A question a step asks before its guidance can be computed — an AWS role's
    purpose. The chosen value goes to the provider.

    With `field`, the choice is also stored in that credential field, and the
    step opens on what was last chosen. The field is one of the spec's own: not
    secret, generated or required, and in no step's `fields` — the choice is
    how it is collected. Without `field`, a choice lasts as long as the page.
    """

    model_config = ConfigDict(extra="forbid")

    legend: str
    options: list[SetupChoiceOption] = Field(min_length=2)
    default: str
    field: str | None = None

    @model_validator(mode="after")
    def _default_is_an_option(self) -> "SetupChoice":
        values = [option.value for option in self.options]
        if len(set(values)) != len(values):
            raise ValueError("setup choice options must be distinct")
        if self.default not in values:
            raise ValueError(f"default {self.default!r} is not one of the options")
        return self


class CredentialSetupStep(BaseModel):
    """One step of a credential's setup.

    `done_when` decides what `setup_pending` reports. Left unset it follows from
    the step: `authorized` for an `authorize` action, `fields` when the step
    collects any, otherwise `never` — guidance and test steps never hold setup
    open.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    title: str
    description: str | None = None
    stage: Literal["create", "setup"] = "setup"
    fields: list[str] = Field(default_factory=list)
    blocks: list[SetupBlock] = Field(default_factory=list)
    provider: str | None = None
    choice: SetupChoice | None = None
    action: Literal["authorize", "test"] | None = None
    done_when: Literal["fields", "authorized", "never"] | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "CredentialSetupStep":
        if self.stage == "create" and (self.provider or self.action or self.choice):
            raise ValueError(
                f"step {self.id!r}: a create step runs before the credential exists, so it "
                "cannot have a provider, a choice or an action"
            )
        if self.choice is not None and self.provider is None:
            raise ValueError(f"step {self.id!r}: a choice is only read by a provider")
        if self.done_when is None:
            self.done_when = (
                "authorized" if self.action == "authorize" else "fields" if self.fields else "never"
            )
        if self.done_when == "authorized" and self.action != "authorize":
            raise ValueError(f"step {self.id!r}: done_when='authorized' needs action='authorize'")
        if self.done_when == "fields" and not self.fields:
            raise ValueError(f"step {self.id!r}: done_when='fields' needs fields to collect")
        return self


# -- the provider ------------------------------------------------------------


class SetupContext(Protocol):
    """What a provider is handed. Implemented by the host.

    `public_fields` holds the credential's **non-secret** fields only, generated
    ones included (an External ID). A secret never reaches a provider, because
    everything a provider returns is rendered in a browser.
    """

    credential_id: str
    workspace_id: str
    credential_type: str
    public_url: str

    @property
    def public_fields(self) -> Mapping[str, str]: ...


@runtime_checkable
class CredentialSetupProvider(Protocol):
    """Computes a step's guidance. Registered under `tamtree.credential_setup`.

    A step names its provider (`CredentialSetupStep.provider`); the provider is
    asked for that step's blocks every time the step is shown, with the user's
    current `choice` when the step has one. A step without a choice is handed
    the choice of the nearest earlier step that names the same provider, so a
    later step can follow what an earlier one asked. Contract (enforced by
    `CredentialSetupProviderContract`):

    - `render` is side-effect free and cheap: it runs on every page view.
    - A step id it does not know renders as `[]`, never an exception — a spec
      may grow a step before its provider does.
    - It names only `credential_types` it actually serves; a step naming a
      provider that does not list the step's type is refused at boot.
    """

    name: ClassVar[str]
    credential_types: ClassVar[tuple[str, ...]]

    async def render(
        self, ctx: SetupContext, step_id: str, choice: str | None
    ) -> list[SetupBlock]: ...
