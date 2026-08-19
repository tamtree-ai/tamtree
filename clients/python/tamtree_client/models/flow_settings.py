from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.flow_settings_test_data_sources import FlowSettingsTestDataSources


T = TypeVar("T", bound="FlowSettings")


@_attrs_define
class FlowSettings:
    """Flow-level settings (WS7). `error_flow_id` names the pipeline flow to
    invoke with the error payload when a top-level run of this flow fails
    (P9.2 error workflows); the payload arrives at that flow's Error Trigger
    node. An error run never dispatches a further error run (no cascades).

        Attributes:
            error_flow_id (Union[None, Unset, str]):
            test_data_sources (Union[Unset, FlowSettingsTestDataSources]):
    """

    error_flow_id: Union[None, Unset, str] = UNSET
    test_data_sources: Union[Unset, "FlowSettingsTestDataSources"] = UNSET

    def to_dict(self) -> dict[str, Any]:
        error_flow_id: Union[None, Unset, str]
        if isinstance(self.error_flow_id, Unset):
            error_flow_id = UNSET
        else:
            error_flow_id = self.error_flow_id

        test_data_sources: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.test_data_sources, Unset):
            test_data_sources = self.test_data_sources.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if error_flow_id is not UNSET:
            field_dict["error_flow_id"] = error_flow_id
        if test_data_sources is not UNSET:
            field_dict["test_data_sources"] = test_data_sources

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_settings_test_data_sources import FlowSettingsTestDataSources

        d = dict(src_dict)

        def _parse_error_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error_flow_id = _parse_error_flow_id(d.pop("error_flow_id", UNSET))

        _test_data_sources = d.pop("test_data_sources", UNSET)
        test_data_sources: Union[Unset, FlowSettingsTestDataSources]
        if isinstance(_test_data_sources, Unset):
            test_data_sources = UNSET
        else:
            test_data_sources = FlowSettingsTestDataSources.from_dict(_test_data_sources)

        flow_settings = cls(
            error_flow_id=error_flow_id,
            test_data_sources=test_data_sources,
        )

        return flow_settings
