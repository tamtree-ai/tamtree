from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.code_test_out_inputs import CodeTestOutInputs
    from ..models.code_test_out_items_type_0_item import CodeTestOutItemsType0Item
    from ..models.code_test_out_variables import CodeTestOutVariables


T = TypeVar("T", bound="CodeTestOut")


@_attrs_define
class CodeTestOut:
    """
    Attributes:
        ok (bool):
        detail (Union[None, Unset, str]):
        duration_ms (Union[Unset, int]):  Default: 0.
        error (Union[None, Unset, str]):
        error_line (Union[None, Unset, int]):
        inputs (Union[Unset, CodeTestOutInputs]):
        items (Union[None, Unset, list['CodeTestOutItemsType0Item']]):
        logs (Union[None, Unset, list[str]]):
        variables (Union[Unset, CodeTestOutVariables]):
    """

    ok: bool
    detail: Union[None, Unset, str] = UNSET
    duration_ms: Union[Unset, int] = 0
    error: Union[None, Unset, str] = UNSET
    error_line: Union[None, Unset, int] = UNSET
    inputs: Union[Unset, "CodeTestOutInputs"] = UNSET
    items: Union[None, Unset, list["CodeTestOutItemsType0Item"]] = UNSET
    logs: Union[None, Unset, list[str]] = UNSET
    variables: Union[Unset, "CodeTestOutVariables"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        detail: Union[None, Unset, str]
        if isinstance(self.detail, Unset):
            detail = UNSET
        else:
            detail = self.detail

        duration_ms = self.duration_ms

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        error_line: Union[None, Unset, int]
        if isinstance(self.error_line, Unset):
            error_line = UNSET
        else:
            error_line = self.error_line

        inputs: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.inputs, Unset):
            inputs = self.inputs.to_dict()

        items: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.items, Unset):
            items = UNSET
        elif isinstance(self.items, list):
            items = []
            for items_type_0_item_data in self.items:
                items_type_0_item = items_type_0_item_data.to_dict()
                items.append(items_type_0_item)

        else:
            items = self.items

        logs: Union[None, Unset, list[str]]
        if isinstance(self.logs, Unset):
            logs = UNSET
        elif isinstance(self.logs, list):
            logs = self.logs

        else:
            logs = self.logs

        variables: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.variables, Unset):
            variables = self.variables.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ok": ok,
            }
        )
        if detail is not UNSET:
            field_dict["detail"] = detail
        if duration_ms is not UNSET:
            field_dict["duration_ms"] = duration_ms
        if error is not UNSET:
            field_dict["error"] = error
        if error_line is not UNSET:
            field_dict["error_line"] = error_line
        if inputs is not UNSET:
            field_dict["inputs"] = inputs
        if items is not UNSET:
            field_dict["items"] = items
        if logs is not UNSET:
            field_dict["logs"] = logs
        if variables is not UNSET:
            field_dict["variables"] = variables

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.code_test_out_inputs import CodeTestOutInputs
        from ..models.code_test_out_items_type_0_item import CodeTestOutItemsType0Item
        from ..models.code_test_out_variables import CodeTestOutVariables

        d = dict(src_dict)
        ok = d.pop("ok")

        def _parse_detail(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        detail = _parse_detail(d.pop("detail", UNSET))

        duration_ms = d.pop("duration_ms", UNSET)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_error_line(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        error_line = _parse_error_line(d.pop("error_line", UNSET))

        _inputs = d.pop("inputs", UNSET)
        inputs: Union[Unset, CodeTestOutInputs]
        if isinstance(_inputs, Unset):
            inputs = UNSET
        else:
            inputs = CodeTestOutInputs.from_dict(_inputs)

        def _parse_items(data: object) -> Union[None, Unset, list["CodeTestOutItemsType0Item"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                items_type_0 = []
                _items_type_0 = data
                for items_type_0_item_data in _items_type_0:
                    items_type_0_item = CodeTestOutItemsType0Item.from_dict(items_type_0_item_data)

                    items_type_0.append(items_type_0_item)

                return items_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["CodeTestOutItemsType0Item"]], data)

        items = _parse_items(d.pop("items", UNSET))

        def _parse_logs(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                logs_type_0 = cast(list[str], data)

                return logs_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        logs = _parse_logs(d.pop("logs", UNSET))

        _variables = d.pop("variables", UNSET)
        variables: Union[Unset, CodeTestOutVariables]
        if isinstance(_variables, Unset):
            variables = UNSET
        else:
            variables = CodeTestOutVariables.from_dict(_variables)

        code_test_out = cls(
            ok=ok,
            detail=detail,
            duration_ms=duration_ms,
            error=error,
            error_line=error_line,
            inputs=inputs,
            items=items,
            logs=logs,
            variables=variables,
        )

        code_test_out.additional_properties = d
        return code_test_out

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
