from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.validation_issue_out_detail_type_0 import ValidationIssueOutDetailType0


T = TypeVar("T", bound="ValidationIssueOut")


@_attrs_define
class ValidationIssueOut:
    """One defect, with the coordinates to fix it: the node and the JSON path
    of the field, where the validator knows them.

        Attributes:
            message (str):
            code (Union[None, Unset, str]):
            detail (Union['ValidationIssueOutDetailType0', None, Unset]):
            field (Union[None, Unset, str]):
            node_id (Union[None, Unset, str]):
    """

    message: str
    code: Union[None, Unset, str] = UNSET
    detail: Union["ValidationIssueOutDetailType0", None, Unset] = UNSET
    field: Union[None, Unset, str] = UNSET
    node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.validation_issue_out_detail_type_0 import ValidationIssueOutDetailType0

        message = self.message

        code: Union[None, Unset, str]
        if isinstance(self.code, Unset):
            code = UNSET
        else:
            code = self.code

        detail: Union[None, Unset, dict[str, Any]]
        if isinstance(self.detail, Unset):
            detail = UNSET
        elif isinstance(self.detail, ValidationIssueOutDetailType0):
            detail = self.detail.to_dict()
        else:
            detail = self.detail

        field: Union[None, Unset, str]
        if isinstance(self.field, Unset):
            field = UNSET
        else:
            field = self.field

        node_id: Union[None, Unset, str]
        if isinstance(self.node_id, Unset):
            node_id = UNSET
        else:
            node_id = self.node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "message": message,
            }
        )
        if code is not UNSET:
            field_dict["code"] = code
        if detail is not UNSET:
            field_dict["detail"] = detail
        if field is not UNSET:
            field_dict["field"] = field
        if node_id is not UNSET:
            field_dict["node_id"] = node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.validation_issue_out_detail_type_0 import ValidationIssueOutDetailType0

        d = dict(src_dict)
        message = d.pop("message")

        def _parse_code(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        code = _parse_code(d.pop("code", UNSET))

        def _parse_detail(data: object) -> Union["ValidationIssueOutDetailType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                detail_type_0 = ValidationIssueOutDetailType0.from_dict(data)

                return detail_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ValidationIssueOutDetailType0", None, Unset], data)

        detail = _parse_detail(d.pop("detail", UNSET))

        def _parse_field(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        field = _parse_field(d.pop("field", UNSET))

        def _parse_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        node_id = _parse_node_id(d.pop("node_id", UNSET))

        validation_issue_out = cls(
            message=message,
            code=code,
            detail=detail,
            field=field,
            node_id=node_id,
        )

        validation_issue_out.additional_properties = d
        return validation_issue_out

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
