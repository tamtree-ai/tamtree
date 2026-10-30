from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.node_patch_in_credentials_type_0 import NodePatchInCredentialsType0
    from ..models.node_patch_in_params_patch import NodePatchInParamsPatch
    from ..models.node_patch_in_settings_type_0 import NodePatchInSettingsType0


T = TypeVar("T", bound="NodePatchIn")


@_attrs_define
class NodePatchIn:
    """One node's change, merged into the **draft** (RFC 7386 merge patch: an
    object merges key by key, anything else replaces, `null` removes). The
    node's `type` cannot change — delete and add it in the full definition.

        Attributes:
            base_revision_id (Union[None, str]): The draft revision this edit started from (`GET …/draft`). Required: a
                stale base is refused 409 `stale_draft` rather than overwriting a newer draft.
            credentials (Union['NodePatchInCredentialsType0', None, Unset]):
            note (Union[None, Unset, str]):
            params_patch (Union[Unset, NodePatchInParamsPatch]):
            settings (Union['NodePatchInSettingsType0', None, Unset]):
    """

    base_revision_id: Union[None, str]
    credentials: Union["NodePatchInCredentialsType0", None, Unset] = UNSET
    note: Union[None, Unset, str] = UNSET
    params_patch: Union[Unset, "NodePatchInParamsPatch"] = UNSET
    settings: Union["NodePatchInSettingsType0", None, Unset] = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.node_patch_in_credentials_type_0 import NodePatchInCredentialsType0
        from ..models.node_patch_in_settings_type_0 import NodePatchInSettingsType0

        base_revision_id: Union[None, str]
        base_revision_id = self.base_revision_id

        credentials: Union[None, Unset, dict[str, Any]]
        if isinstance(self.credentials, Unset):
            credentials = UNSET
        elif isinstance(self.credentials, NodePatchInCredentialsType0):
            credentials = self.credentials.to_dict()
        else:
            credentials = self.credentials

        note: Union[None, Unset, str]
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        params_patch: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.params_patch, Unset):
            params_patch = self.params_patch.to_dict()

        settings: Union[None, Unset, dict[str, Any]]
        if isinstance(self.settings, Unset):
            settings = UNSET
        elif isinstance(self.settings, NodePatchInSettingsType0):
            settings = self.settings.to_dict()
        else:
            settings = self.settings

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "base_revision_id": base_revision_id,
            }
        )
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if note is not UNSET:
            field_dict["note"] = note
        if params_patch is not UNSET:
            field_dict["params_patch"] = params_patch
        if settings is not UNSET:
            field_dict["settings"] = settings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.node_patch_in_credentials_type_0 import NodePatchInCredentialsType0
        from ..models.node_patch_in_params_patch import NodePatchInParamsPatch
        from ..models.node_patch_in_settings_type_0 import NodePatchInSettingsType0

        d = dict(src_dict)

        def _parse_base_revision_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        base_revision_id = _parse_base_revision_id(d.pop("base_revision_id"))

        def _parse_credentials(data: object) -> Union["NodePatchInCredentialsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                credentials_type_0 = NodePatchInCredentialsType0.from_dict(data)

                return credentials_type_0
            except:  # noqa: E722
                pass
            return cast(Union["NodePatchInCredentialsType0", None, Unset], data)

        credentials = _parse_credentials(d.pop("credentials", UNSET))

        def _parse_note(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        note = _parse_note(d.pop("note", UNSET))

        _params_patch = d.pop("params_patch", UNSET)
        params_patch: Union[Unset, NodePatchInParamsPatch]
        if isinstance(_params_patch, Unset):
            params_patch = UNSET
        else:
            params_patch = NodePatchInParamsPatch.from_dict(_params_patch)

        def _parse_settings(data: object) -> Union["NodePatchInSettingsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                settings_type_0 = NodePatchInSettingsType0.from_dict(data)

                return settings_type_0
            except:  # noqa: E722
                pass
            return cast(Union["NodePatchInSettingsType0", None, Unset], data)

        settings = _parse_settings(d.pop("settings", UNSET))

        node_patch_in = cls(
            base_revision_id=base_revision_id,
            credentials=credentials,
            note=note,
            params_patch=params_patch,
            settings=settings,
        )

        return node_patch_in
