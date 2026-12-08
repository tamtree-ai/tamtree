from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.model_profile_create_aws_credential_type_0 import ModelProfileCreateAwsCredentialType0
    from ..models.model_profile_create_params import ModelProfileCreateParams


T = TypeVar("T", bound="ModelProfileCreate")


@_attrs_define
class ModelProfileCreate:
    """
    Attributes:
        model (str):
        name (str):
        provider (str):
        api_key (Union[None, Unset, str]):
        aws_credential (Union['ModelProfileCreateAwsCredentialType0', None, Unset]):
        collection_ids (Union[Unset, list[str]]):
        connection_id (Union[None, Unset, str]):
        is_default (Union[Unset, bool]):  Default: False.
        modality (Union[Unset, str]):  Default: 'chat'.
        params (Union[Unset, ModelProfileCreateParams]):
    """

    model: str
    name: str
    provider: str
    api_key: Union[None, Unset, str] = UNSET
    aws_credential: Union["ModelProfileCreateAwsCredentialType0", None, Unset] = UNSET
    collection_ids: Union[Unset, list[str]] = UNSET
    connection_id: Union[None, Unset, str] = UNSET
    is_default: Union[Unset, bool] = False
    modality: Union[Unset, str] = "chat"
    params: Union[Unset, "ModelProfileCreateParams"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.model_profile_create_aws_credential_type_0 import ModelProfileCreateAwsCredentialType0

        model = self.model

        name = self.name

        provider = self.provider

        api_key: Union[None, Unset, str]
        if isinstance(self.api_key, Unset):
            api_key = UNSET
        else:
            api_key = self.api_key

        aws_credential: Union[None, Unset, dict[str, Any]]
        if isinstance(self.aws_credential, Unset):
            aws_credential = UNSET
        elif isinstance(self.aws_credential, ModelProfileCreateAwsCredentialType0):
            aws_credential = self.aws_credential.to_dict()
        else:
            aws_credential = self.aws_credential

        collection_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.collection_ids, Unset):
            collection_ids = self.collection_ids

        connection_id: Union[None, Unset, str]
        if isinstance(self.connection_id, Unset):
            connection_id = UNSET
        else:
            connection_id = self.connection_id

        is_default = self.is_default

        modality = self.modality

        params: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.params, Unset):
            params = self.params.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "model": model,
                "name": name,
                "provider": provider,
            }
        )
        if api_key is not UNSET:
            field_dict["api_key"] = api_key
        if aws_credential is not UNSET:
            field_dict["aws_credential"] = aws_credential
        if collection_ids is not UNSET:
            field_dict["collection_ids"] = collection_ids
        if connection_id is not UNSET:
            field_dict["connection_id"] = connection_id
        if is_default is not UNSET:
            field_dict["is_default"] = is_default
        if modality is not UNSET:
            field_dict["modality"] = modality
        if params is not UNSET:
            field_dict["params"] = params

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.model_profile_create_aws_credential_type_0 import ModelProfileCreateAwsCredentialType0
        from ..models.model_profile_create_params import ModelProfileCreateParams

        d = dict(src_dict)
        model = d.pop("model")

        name = d.pop("name")

        provider = d.pop("provider")

        def _parse_api_key(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        api_key = _parse_api_key(d.pop("api_key", UNSET))

        def _parse_aws_credential(data: object) -> Union["ModelProfileCreateAwsCredentialType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                aws_credential_type_0 = ModelProfileCreateAwsCredentialType0.from_dict(data)

                return aws_credential_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ModelProfileCreateAwsCredentialType0", None, Unset], data)

        aws_credential = _parse_aws_credential(d.pop("aws_credential", UNSET))

        collection_ids = cast(list[str], d.pop("collection_ids", UNSET))

        def _parse_connection_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        connection_id = _parse_connection_id(d.pop("connection_id", UNSET))

        is_default = d.pop("is_default", UNSET)

        modality = d.pop("modality", UNSET)

        _params = d.pop("params", UNSET)
        params: Union[Unset, ModelProfileCreateParams]
        if isinstance(_params, Unset):
            params = UNSET
        else:
            params = ModelProfileCreateParams.from_dict(_params)

        model_profile_create = cls(
            model=model,
            name=name,
            provider=provider,
            api_key=api_key,
            aws_credential=aws_credential,
            collection_ids=collection_ids,
            connection_id=connection_id,
            is_default=is_default,
            modality=modality,
            params=params,
        )

        model_profile_create.additional_properties = d
        return model_profile_create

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
