import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.model_profile_out_params import ModelProfileOutParams


T = TypeVar("T", bound="ModelProfileOut")


@_attrs_define
class ModelProfileOut:
    """A profile as the models page sees it: the key is redacted to a bool.

    Attributes:
        collection_ids (list[str]):
        created_at (datetime.datetime):
        has_credential (bool):
        id (str):
        is_default (bool):
        modality (str):
        model (str):
        name (str):
        params (ModelProfileOutParams):
        provider (str):
        updated_at (datetime.datetime):
    """

    collection_ids: list[str]
    created_at: datetime.datetime
    has_credential: bool
    id: str
    is_default: bool
    modality: str
    model: str
    name: str
    params: "ModelProfileOutParams"
    provider: str
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        collection_ids = self.collection_ids

        created_at = self.created_at.isoformat()

        has_credential = self.has_credential

        id = self.id

        is_default = self.is_default

        modality = self.modality

        model = self.model

        name = self.name

        params = self.params.to_dict()

        provider = self.provider

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "collection_ids": collection_ids,
                "created_at": created_at,
                "has_credential": has_credential,
                "id": id,
                "is_default": is_default,
                "modality": modality,
                "model": model,
                "name": name,
                "params": params,
                "provider": provider,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.model_profile_out_params import ModelProfileOutParams

        d = dict(src_dict)
        collection_ids = cast(list[str], d.pop("collection_ids"))

        created_at = isoparse(d.pop("created_at"))

        has_credential = d.pop("has_credential")

        id = d.pop("id")

        is_default = d.pop("is_default")

        modality = d.pop("modality")

        model = d.pop("model")

        name = d.pop("name")

        params = ModelProfileOutParams.from_dict(d.pop("params"))

        provider = d.pop("provider")

        updated_at = isoparse(d.pop("updated_at"))

        model_profile_out = cls(
            collection_ids=collection_ids,
            created_at=created_at,
            has_credential=has_credential,
            id=id,
            is_default=is_default,
            modality=modality,
            model=model,
            name=name,
            params=params,
            provider=provider,
            updated_at=updated_at,
        )

        model_profile_out.additional_properties = d
        return model_profile_out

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
