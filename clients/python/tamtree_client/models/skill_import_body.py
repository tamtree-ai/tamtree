from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.skill_import_body_config import SkillImportBodyConfig


T = TypeVar("T", bound="SkillImportBody")


@_attrs_define
class SkillImportBody:
    """
    Attributes:
        source (str):
        config (Union[Unset, SkillImportBodyConfig]):
        credential_id (Union[Unset, str]):  Default: ''.
    """

    source: str
    config: Union[Unset, "SkillImportBodyConfig"] = UNSET
    credential_id: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        source = self.source

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        credential_id = self.credential_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "source": source,
            }
        )
        if config is not UNSET:
            field_dict["config"] = config
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.skill_import_body_config import SkillImportBodyConfig

        d = dict(src_dict)
        source = d.pop("source")

        _config = d.pop("config", UNSET)
        config: Union[Unset, SkillImportBodyConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = SkillImportBodyConfig.from_dict(_config)

        credential_id = d.pop("credential_id", UNSET)

        skill_import_body = cls(
            source=source,
            config=config,
            credential_id=credential_id,
        )

        skill_import_body.additional_properties = d
        return skill_import_body

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
