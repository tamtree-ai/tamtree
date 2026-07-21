from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.node_settings_on_error import NodeSettingsOnError
from ..types import UNSET, Unset

T = TypeVar("T", bound="NodeSettings")


@_attrs_define
class NodeSettings:
    """
    Attributes:
        max_retries (Union[Unset, int]):  Default: 3.
        on_error (Union[Unset, NodeSettingsOnError]):  Default: NodeSettingsOnError.STOP.
        retry_on_fail (Union[Unset, bool]):  Default: False.
        timeout_s (Union[None, Unset, int]):
    """

    max_retries: Union[Unset, int] = 3
    on_error: Union[Unset, NodeSettingsOnError] = NodeSettingsOnError.STOP
    retry_on_fail: Union[Unset, bool] = False
    timeout_s: Union[None, Unset, int] = UNSET

    def to_dict(self) -> dict[str, Any]:
        max_retries = self.max_retries

        on_error: Union[Unset, str] = UNSET
        if not isinstance(self.on_error, Unset):
            on_error = self.on_error.value

        retry_on_fail = self.retry_on_fail

        timeout_s: Union[None, Unset, int]
        if isinstance(self.timeout_s, Unset):
            timeout_s = UNSET
        else:
            timeout_s = self.timeout_s

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if max_retries is not UNSET:
            field_dict["max_retries"] = max_retries
        if on_error is not UNSET:
            field_dict["on_error"] = on_error
        if retry_on_fail is not UNSET:
            field_dict["retry_on_fail"] = retry_on_fail
        if timeout_s is not UNSET:
            field_dict["timeout_s"] = timeout_s

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        max_retries = d.pop("max_retries", UNSET)

        _on_error = d.pop("on_error", UNSET)
        on_error: Union[Unset, NodeSettingsOnError]
        if isinstance(_on_error, Unset):
            on_error = UNSET
        else:
            on_error = NodeSettingsOnError(_on_error)

        retry_on_fail = d.pop("retry_on_fail", UNSET)

        def _parse_timeout_s(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        timeout_s = _parse_timeout_s(d.pop("timeout_s", UNSET))

        node_settings = cls(
            max_retries=max_retries,
            on_error=on_error,
            retry_on_fail=retry_on_fail,
            timeout_s=timeout_s,
        )

        return node_settings
