from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.skill_import_in_config import SkillImportInConfig


T = TypeVar("T", bound="SkillImportIn")


@_attrs_define
class SkillImportIn:
    """
    Attributes:
        config (Union[Unset, SkillImportInConfig]):
        credential_id (Union[Unset, str]):  Default: ''.
        source (Union[Unset, str]):  Default: 'git'.
    """

    config: Union[Unset, "SkillImportInConfig"] = UNSET
    credential_id: Union[Unset, str] = ""
    source: Union[Unset, str] = "git"

    def to_dict(self) -> dict[str, Any]:
        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        credential_id = self.credential_id

        source = self.source

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if config is not UNSET:
            field_dict["config"] = config
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.skill_import_in_config import SkillImportInConfig

        d = dict(src_dict)
        _config = d.pop("config", UNSET)
        config: Union[Unset, SkillImportInConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = SkillImportInConfig.from_dict(_config)

        credential_id = d.pop("credential_id", UNSET)

        source = d.pop("source", UNSET)

        skill_import_in = cls(
            config=config,
            credential_id=credential_id,
            source=source,
        )

        return skill_import_in
