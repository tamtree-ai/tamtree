from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.node_instance_credentials import NodeInstanceCredentials
    from ..models.node_instance_params import NodeInstanceParams
    from ..models.node_settings import NodeSettings


T = TypeVar("T", bound="NodeInstance")


@_attrs_define
class NodeInstance:
    """
    Attributes:
        id (str):
        position (list[float]):
        type_ (str):
        credentials (Union[Unset, NodeInstanceCredentials]):
        note (Union[None, Unset, str]):
        params (Union[Unset, NodeInstanceParams]):
        settings (Union[Unset, NodeSettings]):
        type_version (Union[Unset, int]):  Default: 1.
    """

    id: str
    position: list[float]
    type_: str
    credentials: Union[Unset, "NodeInstanceCredentials"] = UNSET
    note: Union[None, Unset, str] = UNSET
    params: Union[Unset, "NodeInstanceParams"] = UNSET
    settings: Union[Unset, "NodeSettings"] = UNSET
    type_version: Union[Unset, int] = 1

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        position = []
        for position_item_data in self.position:
            position_item: float
            position_item = position_item_data
            position.append(position_item)

        type_ = self.type_

        credentials: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.credentials, Unset):
            credentials = self.credentials.to_dict()

        note: Union[None, Unset, str]
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        params: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.params, Unset):
            params = self.params.to_dict()

        settings: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.settings, Unset):
            settings = self.settings.to_dict()

        type_version = self.type_version

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "position": position,
                "type": type_,
            }
        )
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if note is not UNSET:
            field_dict["note"] = note
        if params is not UNSET:
            field_dict["params"] = params
        if settings is not UNSET:
            field_dict["settings"] = settings
        if type_version is not UNSET:
            field_dict["type_version"] = type_version

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.node_instance_credentials import NodeInstanceCredentials
        from ..models.node_instance_params import NodeInstanceParams
        from ..models.node_settings import NodeSettings

        d = dict(src_dict)
        id = d.pop("id")

        position = []
        _position = d.pop("position")
        for position_item_data in _position:

            def _parse_position_item(data: object) -> float:
                return cast(float, data)

            position_item = _parse_position_item(position_item_data)

            position.append(position_item)

        type_ = d.pop("type")

        _credentials = d.pop("credentials", UNSET)
        credentials: Union[Unset, NodeInstanceCredentials]
        if isinstance(_credentials, Unset):
            credentials = UNSET
        else:
            credentials = NodeInstanceCredentials.from_dict(_credentials)

        def _parse_note(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        note = _parse_note(d.pop("note", UNSET))

        _params = d.pop("params", UNSET)
        params: Union[Unset, NodeInstanceParams]
        if isinstance(_params, Unset):
            params = UNSET
        else:
            params = NodeInstanceParams.from_dict(_params)

        _settings = d.pop("settings", UNSET)
        settings: Union[Unset, NodeSettings]
        if isinstance(_settings, Unset):
            settings = UNSET
        else:
            settings = NodeSettings.from_dict(_settings)

        type_version = d.pop("type_version", UNSET)

        node_instance = cls(
            id=id,
            position=position,
            type_=type_,
            credentials=credentials,
            note=note,
            params=params,
            settings=settings,
            type_version=type_version,
        )

        return node_instance
