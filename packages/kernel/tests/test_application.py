"""The application extension loader (`tamtree_kernel.application`): none, one,
two, a version it does not support, switched off, and a broken one."""

import importlib.metadata
from collections.abc import Callable, Iterable

import pytest
from tamtree_kernel.application import (
    APPLICATION_ENTRY_POINT_GROUP,
    APPLICATION_EXTENSION_ENV,
    ApplicationExtension,
    ApplicationExtensionBase,
    ApplicationExtensionError,
    load_application_extension,
    validate_application_extension,
)
from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS


class Good(ApplicationExtensionBase):
    name = "good"
    edition = "test"
    ext_version = "^1.0"


class Other(Good):
    name = "other"


class TooNew(Good):
    ext_version = "^2.0"


class BadName(Good):
    name = "Not A Name"


class NoEdition(Good):
    edition = ""


class BadRange(Good):
    ext_version = "whenever"


INSTANCE = Good()
NOT_AN_EXTENSION = object()


def _provider(*targets: str) -> Callable[[], Iterable[importlib.metadata.EntryPoint]]:
    def provide() -> list[importlib.metadata.EntryPoint]:
        return [
            importlib.metadata.EntryPoint(
                name=target.lower(),
                value=f"{__name__}:{target}",
                group=APPLICATION_ENTRY_POINT_GROUP,
            )
            for target in targets
        ]

    return provide


def _load(*targets: str, environ: dict[str, str] | None = None) -> ApplicationExtension | None:
    return load_application_extension(
        host_version="1.0.0", provider=_provider(*targets), environ=environ or {}
    )


def test_none_installed_is_none() -> None:
    assert _load() is None


def test_the_real_environment_has_none_by_default() -> None:
    # No entry point in this workspace's default install names the group.
    assert load_application_extension(host_version="1.0.0", environ={}) is None


def test_one_installed_loads_from_a_class() -> None:
    extension = _load("Good")
    assert isinstance(extension, Good)
    assert (extension.name, extension.edition) == ("good", "test")


def test_one_installed_loads_from_an_instance() -> None:
    assert _load("INSTANCE") is INSTANCE


def test_the_base_class_contributes_nothing() -> None:
    extension = Good()
    assert extension.features() == []
    assert extension.routers() == []
    assert extension.workflows("tamtree-system") == []
    assert extension.activities(None) == []
    assert extension.migrations() is None


def test_two_installed_refuses_and_names_both() -> None:
    with pytest.raises(ApplicationExtensionError, match="2 application extensions") as raised:
        _load("Good", "Other")
    assert "good" in str(raised.value) and "other" in str(raised.value)
    assert APPLICATION_EXTENSION_ENV in str(raised.value)


def test_an_unsupported_facade_version_refuses_and_names_both_versions() -> None:
    with pytest.raises(ApplicationExtensionError) as raised:
        _load("TooNew")
    assert "^2.0" in str(raised.value) and "1.0.0" in str(raised.value)


def test_a_newer_minor_of_the_same_major_is_supported() -> None:
    extension = load_application_extension(
        host_version="1.4.0", provider=_provider("Good"), environ={}
    )
    assert isinstance(extension, Good)


@pytest.mark.parametrize("value", ["off", "OFF", " Off "])
def test_switched_off_loads_nothing_even_when_two_are_installed(value: str) -> None:
    assert _load("Good", "Other", environ={APPLICATION_EXTENSION_ENV: value}) is None


def test_any_other_value_of_the_switch_loads() -> None:
    assert isinstance(_load("Good", environ={APPLICATION_EXTENSION_ENV: "on"}), Good)


@pytest.mark.parametrize(
    ("target", "message"),
    [
        ("NOT_AN_EXTENSION", "does not implement ApplicationExtension"),
        ("BadName", "lowercase letters"),
        ("NoEdition", "declares no edition"),
        ("BadRange", "not a version requirement"),
        ("Missing", "failed to import"),
    ],
)
def test_a_broken_extension_refuses_with_the_reason(target: str, message: str) -> None:
    with pytest.raises(ApplicationExtensionError, match=message):
        _load(target)


def test_validate_returns_the_extension_it_was_given() -> None:
    assert validate_application_extension(INSTANCE, host_version="1.0.0") is INSTANCE


def test_the_group_is_not_a_plugin_family() -> None:
    # A plugin is discovered through the family groups and confined by its
    # manifest. This group must stay out of them, or plugin discovery would
    # load an application extension as a plugin.
    assert APPLICATION_ENTRY_POINT_GROUP not in ENTRY_POINT_GROUPS
