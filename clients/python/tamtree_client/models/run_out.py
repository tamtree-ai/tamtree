import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.run_out_error_type_0 import RunOutErrorType0
    from ..models.run_out_metadata_type_0 import RunOutMetadataType0


T = TypeVar("T", bound="RunOut")


@_attrs_define
class RunOut:
    """
    Attributes:
        completed_at (Union[None, datetime.datetime]):
        created_at (datetime.datetime):
        error (Union['RunOutErrorType0', None]):
        flow_id (str):
        flow_version (int):
        id (str):
        started_at (Union[None, datetime.datetime]):
        status (str):
        end_user_id (Union[None, Unset, str]):
        metadata (Union['RunOutMetadataType0', None, Unset]):
        metered_steps (Union[Unset, int]):  Default: 0.
        output_ref (Union[None, Unset, str]):
        pinned_steps (Union[Unset, int]):  Default: 0.
        tokens_in (Union[Unset, int]):  Default: 0.
        tokens_out (Union[Unset, int]):  Default: 0.
        total_cost_usd (Union[Unset, float]):  Default: 0.0.
        trigger_type (Union[None, Unset, str]):
        unpriced_steps (Union[Unset, int]):  Default: 0.
    """

    completed_at: Union[None, datetime.datetime]
    created_at: datetime.datetime
    error: Union["RunOutErrorType0", None]
    flow_id: str
    flow_version: int
    id: str
    started_at: Union[None, datetime.datetime]
    status: str
    end_user_id: Union[None, Unset, str] = UNSET
    metadata: Union["RunOutMetadataType0", None, Unset] = UNSET
    metered_steps: Union[Unset, int] = 0
    output_ref: Union[None, Unset, str] = UNSET
    pinned_steps: Union[Unset, int] = 0
    tokens_in: Union[Unset, int] = 0
    tokens_out: Union[Unset, int] = 0
    total_cost_usd: Union[Unset, float] = 0.0
    trigger_type: Union[None, Unset, str] = UNSET
    unpriced_steps: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.run_out_error_type_0 import RunOutErrorType0
        from ..models.run_out_metadata_type_0 import RunOutMetadataType0

        completed_at: Union[None, str]
        if isinstance(self.completed_at, datetime.datetime):
            completed_at = self.completed_at.isoformat()
        else:
            completed_at = self.completed_at

        created_at = self.created_at.isoformat()

        error: Union[None, dict[str, Any]]
        if isinstance(self.error, RunOutErrorType0):
            error = self.error.to_dict()
        else:
            error = self.error

        flow_id = self.flow_id

        flow_version = self.flow_version

        id = self.id

        started_at: Union[None, str]
        if isinstance(self.started_at, datetime.datetime):
            started_at = self.started_at.isoformat()
        else:
            started_at = self.started_at

        status = self.status

        end_user_id: Union[None, Unset, str]
        if isinstance(self.end_user_id, Unset):
            end_user_id = UNSET
        else:
            end_user_id = self.end_user_id

        metadata: Union[None, Unset, dict[str, Any]]
        if isinstance(self.metadata, Unset):
            metadata = UNSET
        elif isinstance(self.metadata, RunOutMetadataType0):
            metadata = self.metadata.to_dict()
        else:
            metadata = self.metadata

        metered_steps = self.metered_steps

        output_ref: Union[None, Unset, str]
        if isinstance(self.output_ref, Unset):
            output_ref = UNSET
        else:
            output_ref = self.output_ref

        pinned_steps = self.pinned_steps

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        total_cost_usd = self.total_cost_usd

        trigger_type: Union[None, Unset, str]
        if isinstance(self.trigger_type, Unset):
            trigger_type = UNSET
        else:
            trigger_type = self.trigger_type

        unpriced_steps = self.unpriced_steps

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "completed_at": completed_at,
                "created_at": created_at,
                "error": error,
                "flow_id": flow_id,
                "flow_version": flow_version,
                "id": id,
                "started_at": started_at,
                "status": status,
            }
        )
        if end_user_id is not UNSET:
            field_dict["end_user_id"] = end_user_id
        if metadata is not UNSET:
            field_dict["metadata"] = metadata
        if metered_steps is not UNSET:
            field_dict["metered_steps"] = metered_steps
        if output_ref is not UNSET:
            field_dict["output_ref"] = output_ref
        if pinned_steps is not UNSET:
            field_dict["pinned_steps"] = pinned_steps
        if tokens_in is not UNSET:
            field_dict["tokens_in"] = tokens_in
        if tokens_out is not UNSET:
            field_dict["tokens_out"] = tokens_out
        if total_cost_usd is not UNSET:
            field_dict["total_cost_usd"] = total_cost_usd
        if trigger_type is not UNSET:
            field_dict["trigger_type"] = trigger_type
        if unpriced_steps is not UNSET:
            field_dict["unpriced_steps"] = unpriced_steps

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_out_error_type_0 import RunOutErrorType0
        from ..models.run_out_metadata_type_0 import RunOutMetadataType0

        d = dict(src_dict)

        def _parse_completed_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                completed_at_type_0 = isoparse(data)

                return completed_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        completed_at = _parse_completed_at(d.pop("completed_at"))

        created_at = isoparse(d.pop("created_at"))

        def _parse_error(data: object) -> Union["RunOutErrorType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                error_type_0 = RunOutErrorType0.from_dict(data)

                return error_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RunOutErrorType0", None], data)

        error = _parse_error(d.pop("error"))

        flow_id = d.pop("flow_id")

        flow_version = d.pop("flow_version")

        id = d.pop("id")

        def _parse_started_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                started_at_type_0 = isoparse(data)

                return started_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        started_at = _parse_started_at(d.pop("started_at"))

        status = d.pop("status")

        def _parse_end_user_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        end_user_id = _parse_end_user_id(d.pop("end_user_id", UNSET))

        def _parse_metadata(data: object) -> Union["RunOutMetadataType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metadata_type_0 = RunOutMetadataType0.from_dict(data)

                return metadata_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RunOutMetadataType0", None, Unset], data)

        metadata = _parse_metadata(d.pop("metadata", UNSET))

        metered_steps = d.pop("metered_steps", UNSET)

        def _parse_output_ref(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        output_ref = _parse_output_ref(d.pop("output_ref", UNSET))

        pinned_steps = d.pop("pinned_steps", UNSET)

        tokens_in = d.pop("tokens_in", UNSET)

        tokens_out = d.pop("tokens_out", UNSET)

        total_cost_usd = d.pop("total_cost_usd", UNSET)

        def _parse_trigger_type(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        trigger_type = _parse_trigger_type(d.pop("trigger_type", UNSET))

        unpriced_steps = d.pop("unpriced_steps", UNSET)

        run_out = cls(
            completed_at=completed_at,
            created_at=created_at,
            error=error,
            flow_id=flow_id,
            flow_version=flow_version,
            id=id,
            started_at=started_at,
            status=status,
            end_user_id=end_user_id,
            metadata=metadata,
            metered_steps=metered_steps,
            output_ref=output_ref,
            pinned_steps=pinned_steps,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            total_cost_usd=total_cost_usd,
            trigger_type=trigger_type,
            unpriced_steps=unpriced_steps,
        )

        run_out.additional_properties = d
        return run_out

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
