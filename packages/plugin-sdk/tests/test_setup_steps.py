"""§7 credential setup — the step model and the block vocabulary (ADR 0008).

The vocabulary is the security boundary for contributed guidance (https links
only, bounded downloads, no markup), and the spec checks are what keep a
declared setup renderable: every field collectable exactly once, and the save
falling between the create and setup stages.
"""

import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import (
    CommandBlock,
    CredentialFieldSpec,
    CredentialSetupStep,
    CredentialTypeSpec,
    DownloadBlock,
    HowtoItem,
    LinkBlock,
    SetupChoice,
    SetupChoiceOption,
)
from tamtree_plugin_sdk.credential_setup import DOWNLOAD_MAX_BYTES

# -- blocks --------------------------------------------------------------------


def test_a_link_must_be_https() -> None:
    LinkBlock(label="Open", url="https://console.aws.amazon.com/")
    for url in ("javascript:alert(1)", "data:text/html,x", "http://example.com"):
        with pytest.raises(ValidationError, match="https"):
            LinkBlock(label="Open", url=url)


def test_a_command_declares_only_placeholders_it_contains() -> None:
    CommandBlock(
        label="CLI",
        value="aws sts get-caller-identity --profile <profile>",
        placeholders=["<profile>"],
    )
    with pytest.raises(ValidationError, match="do not appear"):
        CommandBlock(label="CLI", value="aws sts get-caller-identity", placeholders=["<region>"])


def test_a_howto_placeholder_needs_a_command() -> None:
    with pytest.raises(ValidationError, match="need a command"):
        HowtoItem(title="t", body="b", placeholders=["<region>"])


def test_a_download_is_bounded_and_named_plainly() -> None:
    DownloadBlock(label="Template", filename="role.yaml", body="x")
    with pytest.raises(ValidationError):
        DownloadBlock(label="Template", filename="../etc/passwd", body="x")
    with pytest.raises(ValidationError, match="limited"):
        DownloadBlock(label="Template", filename="big.yaml", body="x" * (DOWNLOAD_MAX_BYTES + 1))


def test_a_choice_defaults_to_one_of_its_options() -> None:
    options = [SetupChoiceOption(value="a", label="A"), SetupChoiceOption(value="b", label="B")]
    SetupChoice(legend="Which", options=options, default="a")
    with pytest.raises(ValidationError, match="not one of the options"):
        SetupChoice(legend="Which", options=options, default="c")


# -- a step --------------------------------------------------------------------


def test_done_when_follows_from_the_step() -> None:
    assert CredentialSetupStep(id="a", title="A", fields=["x"]).done_when == "fields"
    assert CredentialSetupStep(id="b", title="B", action="authorize").done_when == "authorized"
    assert CredentialSetupStep(id="c", title="C", action="test").done_when == "never"
    assert CredentialSetupStep(id="d", title="D", provider="p").done_when == "never"


def test_a_create_step_cannot_need_the_saved_credential() -> None:
    for extra in ({"provider": "p"}, {"action": "test"}):
        with pytest.raises(ValidationError, match="before the credential exists"):
            CredentialSetupStep(id="a", title="A", stage="create", **extra)  # type: ignore[arg-type]


def test_an_inconsistent_done_when_is_refused() -> None:
    with pytest.raises(ValidationError, match="needs action='authorize'"):
        CredentialSetupStep(id="a", title="A", fields=["x"], done_when="authorized")
    with pytest.raises(ValidationError, match="needs fields"):
        CredentialSetupStep(id="a", title="A", done_when="fields")


def test_a_choice_needs_a_provider_to_read_it() -> None:
    choice = SetupChoice(
        legend="Which",
        options=[SetupChoiceOption(value="a", label="A"), SetupChoiceOption(value="b", label="B")],
        default="a",
    )
    with pytest.raises(ValidationError, match="only read by a provider"):
        CredentialSetupStep(id="a", title="A", choice=choice)


# -- a spec's setup --------------------------------------------------------------

_FIELDS = [
    CredentialFieldSpec(name="token", label="Token", secret=True),
    CredentialFieldSpec(name="account", label="Account", required=False),
    CredentialFieldSpec(name="nonce", label="Nonce", generated=True),
]


def _spec(*steps: CredentialSetupStep, auth_kind: str = "api_key") -> CredentialTypeSpec:
    return CredentialTypeSpec(
        type="acme",
        display_name="Acme",
        description="",
        auth_kind=auth_kind,
        fields=_FIELDS,
        setup=list(steps),
    )


def test_a_coherent_setup_is_accepted() -> None:
    spec = _spec(
        CredentialSetupStep(id="key", title="Key", stage="create", fields=["token"]),
        CredentialSetupStep(id="link", title="Link", fields=["account"]),
    )
    assert [step.id for step in spec.effective_setup()] == ["key", "link"]


@pytest.mark.parametrize(
    ("steps", "match"),
    [
        ([], "at least one step"),
        (
            [
                CredentialSetupStep(id="a", title="A", fields=["token"]),
                CredentialSetupStep(id="a", title="A", fields=["account"]),
            ],
            "unique",
        ),
        (
            [
                CredentialSetupStep(id="a", title="A", fields=["token", "account"]),
                CredentialSetupStep(id="b", title="B", stage="create", provider=None, fields=[]),
            ],
            "comes before",
        ),
        (
            [CredentialSetupStep(id="a", title="A", fields=["token", "account", "nonce"])],
            "generated",
        ),
        (
            [CredentialSetupStep(id="a", title="A", fields=["token", "account", "nope"])],
            "unknown field",
        ),
        (
            [
                CredentialSetupStep(id="a", title="A", fields=["token", "account"]),
                CredentialSetupStep(id="b", title="B", fields=["token"]),
            ],
            "more than one",
        ),
        ([CredentialSetupStep(id="a", title="A", fields=["token"])], "in no setup step"),
        (
            [
                CredentialSetupStep(id="a", title="A", fields=["token", "account"]),
                CredentialSetupStep(id="b", title="B", action="authorize"),
            ],
            "only an oauth2 type",
        ),
    ],
)
def test_an_incoherent_setup_is_refused(steps: list[CredentialSetupStep], match: str) -> None:
    with pytest.raises(ValidationError, match=match):
        _spec(*steps)


def _asks(field: str | None) -> CredentialSetupStep:
    choice = SetupChoice(
        legend="Which",
        options=[SetupChoiceOption(value="a", label="A"), SetupChoiceOption(value="b", label="B")],
        default="a",
        field=field,
    )
    return CredentialSetupStep(id="ask", title="Ask", provider="acme", choice=choice)


def test_a_choice_may_be_stored_in_a_field_no_step_types() -> None:
    """The choice is how that field is collected, so it needs no step of its own."""
    spec = _spec(CredentialSetupStep(id="key", title="Key", fields=["token"]), _asks("account"))
    assert spec.effective_setup()[1].choice.field == "account"  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("steps", "match"),
    [
        (
            [CredentialSetupStep(id="a", title="A", fields=["token", "account"]), _asks("nope")],
            "unknown field 'nope'",
        ),
        # A secret never reaches a provider; a generated one is Tamtree's to write.
        (
            [CredentialSetupStep(id="a", title="A", fields=["account"]), _asks("token")],
            "not secret, generated or required",
        ),
        (
            [CredentialSetupStep(id="a", title="A", fields=["token", "account"]), _asks("nonce")],
            "not secret, generated or required",
        ),
        # Radios and a text box for one field would disagree.
        (
            [CredentialSetupStep(id="a", title="A", fields=["token", "account"]), _asks("account")],
            "more than one",
        ),
    ],
)
def test_a_choice_stored_in_the_wrong_field_is_refused(
    steps: list[CredentialSetupStep], match: str
) -> None:
    with pytest.raises(ValidationError, match=match):
        _spec(*steps)


def test_a_plain_type_gets_one_create_step_with_every_typed_field() -> None:
    spec = CredentialTypeSpec(
        type="acme", display_name="Acme", description="", auth_kind="api_key", fields=_FIELDS
    )
    (step,) = spec.effective_setup()
    assert (step.id, step.stage, step.fields) == ("secret", "create", ["token", "account"])


def test_an_oauth_type_also_gets_a_sign_in_step() -> None:
    spec = CredentialTypeSpec(
        type="acme", display_name="Acme", description="", auth_kind="oauth2", fields=_FIELDS
    )
    secret, connect = spec.effective_setup()
    assert secret.stage == "create"
    assert (connect.id, connect.stage, connect.action, connect.done_when) == (
        "connect",
        "setup",
        "authorize",
        "authorized",
    )
