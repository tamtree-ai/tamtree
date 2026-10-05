from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.model_profile_update_aws_credential_type_0 import ModelProfileUpdateAwsCredentialType0
    from ..models.model_profile_update_params_type_0 import ModelProfileUpdateParamsType0


T = TypeVar("T", bound="ModelProfileUpdate")


@_attrs_define
class ModelProfileUpdate:
    """Partial update. Each credential field is tri-state: absent/None = keep
    the stored credential, an empty value (``""`` for `api_key` and
    `connection_id`, ``{}`` for `aws_credential`) = remove it, anything else =
    replace it. A request may carry at most one of `api_key` /
    `aws_credential` / `connection_id` (a profile holds one credential row).
    Removing or replacing a connection only unpoints the model: the connection
    is shared and stays.

        Attributes:
            api_key (Union[None, Unset, str]):
            aws_credential (Union['ModelProfileUpdateAwsCredentialType0', None, Unset]):
            collection_ids (Union[None, Unset, list[str]]):
            connection_id (Union[None, Unset, str]):
            is_default (Union[None, Unset, bool]):
            modality (Union[None, Unset, str]):
            model (Union[None, Unset, str]):
            name (Union[None, Unset, str]):
            params (Union['ModelProfileUpdateParamsType0', None, Unset]):
            provider (Union[None, Unset, str]):
    """

    api_key: Union[None, Unset, str] = UNSET
    aws_credential: Union["ModelProfileUpdateAwsCredentialType0", None, Unset] = UNSET
    collection_ids: Union[None, Unset, list[str]] = UNSET
    connection_id: Union[None, Unset, str] = UNSET
    is_default: Union[None, Unset, bool] = UNSET
    modality: Union[None, Unset, str] = UNSET
    model: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    params: Union["ModelProfileUpdateParamsType0", None, Unset] = UNSET
    provider: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.model_profile_update_aws_credential_type_0 import ModelProfileUpdateAwsCredentialType0
        from ..models.model_profile_update_params_type_0 import ModelProfileUpdateParamsType0

        api_key: Union[None, Unset, str]
        if isinstance(self.api_key, Unset):
            api_key = UNSET
        else:
            api_key = self.api_key

        aws_credential: Union[None, Unset, dict[str, Any]]
        if isinstance(self.aws_credential, Unset):
            aws_credential = UNSET
        elif isinstance(self.aws_credential, ModelProfileUpdateAwsCredentialType0):
            aws_credential = self.aws_credential.to_dict()
        else:
            aws_credential = self.aws_credential

        collection_ids: Union[None, Unset, list[str]]
        if isinstance(self.collection_ids, Unset):
            collection_ids = UNSET
        elif isinstance(self.collection_ids, list):
            collection_ids = self.collection_ids

        else:
            collection_ids = self.collection_ids

        connection_id: Union[None, Unset, str]
        if isinstance(self.connection_id, Unset):
            connection_id = UNSET
        else:
            connection_id = self.connection_id

        is_default: Union[None, Unset, bool]
        if isinstance(self.is_default, Unset):
            is_default = UNSET
        else:
            is_default = self.is_default

        modality: Union[None, Unset, str]
        if isinstance(self.modality, Unset):
            modality = UNSET
        else:
            modality = self.modality

        model: Union[None, Unset, str]
        if isinstance(self.model, Unset):
            model = UNSET
        else:
            model = self.model

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        params: Union[None, Unset, dict[str, Any]]
        if isinstance(self.params, Unset):
            params = UNSET
        elif isinstance(self.params, ModelProfileUpdateParamsType0):
            params = self.params.to_dict()
        else:
            params = self.params

        provider: Union[None, Unset, str]
        if isinstance(self.provider, Unset):
            provider = UNSET
        else:
            provider = self.provider

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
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
        if model is not UNSET:
            field_dict["model"] = model
        if name is not UNSET:
            field_dict["name"] = name
        if params is not UNSET:
            field_dict["params"] = params
        if provider is not UNSET:
            field_dict["provider"] = provider

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.model_profile_update_aws_credential_type_0 import ModelProfileUpdateAwsCredentialType0
        from ..models.model_profile_update_params_type_0 import ModelProfileUpdateParamsType0

        d = dict(src_dict)

        def _parse_api_key(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        api_key = _parse_api_key(d.pop("api_key", UNSET))

        def _parse_aws_credential(data: object) -> Union["ModelProfileUpdateAwsCredentialType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                aws_credential_type_0 = ModelProfileUpdateAwsCredentialType0.from_dict(data)

                return aws_credential_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ModelProfileUpdateAwsCredentialType0", None, Unset], data)

        aws_credential = _parse_aws_credential(d.pop("aws_credential", UNSET))

        def _parse_collection_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                collection_ids_type_0 = cast(list[str], data)

                return collection_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        collection_ids = _parse_collection_ids(d.pop("collection_ids", UNSET))

        def _parse_connection_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        connection_id = _parse_connection_id(d.pop("connection_id", UNSET))

        def _parse_is_default(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        is_default = _parse_is_default(d.pop("is_default", UNSET))

        def _parse_modality(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        modality = _parse_modality(d.pop("modality", UNSET))

        def _parse_model(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model = _parse_model(d.pop("model", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_params(data: object) -> Union["ModelProfileUpdateParamsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                params_type_0 = ModelProfileUpdateParamsType0.from_dict(data)

                return params_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ModelProfileUpdateParamsType0", None, Unset], data)

        params = _parse_params(d.pop("params", UNSET))

        def _parse_provider(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        provider = _parse_provider(d.pop("provider", UNSET))

        model_profile_update = cls(
            api_key=api_key,
            aws_credential=aws_credential,
            collection_ids=collection_ids,
            connection_id=connection_id,
            is_default=is_default,
            modality=modality,
            model=model,
            name=name,
            params=params,
            provider=provider,
        )

        model_profile_update.additional_properties = d
        return model_profile_update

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
