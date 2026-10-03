from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AwsSetup")


@_attrs_define
class AwsSetup:
    """
    Attributes:
        cli_command (str):
        external_id (str):
        principal_arn (Union[None, str]):
        quick_create_url (Union[None, str]):
        template_body (str):
        template_url (Union[None, str]):
    """

    cli_command: str
    external_id: str
    principal_arn: Union[None, str]
    quick_create_url: Union[None, str]
    template_body: str
    template_url: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        cli_command = self.cli_command

        external_id = self.external_id

        principal_arn: Union[None, str]
        principal_arn = self.principal_arn

        quick_create_url: Union[None, str]
        quick_create_url = self.quick_create_url

        template_body = self.template_body

        template_url: Union[None, str]
        template_url = self.template_url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "cli_command": cli_command,
                "external_id": external_id,
                "principal_arn": principal_arn,
                "quick_create_url": quick_create_url,
                "template_body": template_body,
                "template_url": template_url,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        cli_command = d.pop("cli_command")

        external_id = d.pop("external_id")

        def _parse_principal_arn(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        principal_arn = _parse_principal_arn(d.pop("principal_arn"))

        def _parse_quick_create_url(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        quick_create_url = _parse_quick_create_url(d.pop("quick_create_url"))

        template_body = d.pop("template_body")

        def _parse_template_url(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        template_url = _parse_template_url(d.pop("template_url"))

        aws_setup = cls(
            cli_command=cli_command,
            external_id=external_id,
            principal_arn=principal_arn,
            quick_create_url=quick_create_url,
            template_body=template_body,
            template_url=template_url,
        )

        aws_setup.additional_properties = d
        return aws_setup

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
