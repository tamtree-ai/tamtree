from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="FlowSettings")


@_attrs_define
class FlowSettings:
    """Flow-level settings (WS7). `error_flow_id` names the pipeline flow to
    invoke with the error payload when a top-level run of this flow fails
    (P9.2 error workflows); the payload arrives at that flow's Error Trigger
    node. An error run never dispatches a further error run (no cascades).

        Attributes:
            error_flow_id (Union[None, Unset, str]):
    """

    error_flow_id: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        error_flow_id: Union[None, Unset, str]
        if isinstance(self.error_flow_id, Unset):
            error_flow_id = UNSET
        else:
            error_flow_id = self.error_flow_id

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if error_flow_id is not UNSET:
            field_dict["error_flow_id"] = error_flow_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_error_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error_flow_id = _parse_error_flow_id(d.pop("error_flow_id", UNSET))

        flow_settings = cls(
            error_flow_id=error_flow_id,
        )

        return flow_settings
