import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.approval_out_metadata_type_0 import ApprovalOutMetadataType0
    from ..models.approval_out_pending_tool_type_0 import ApprovalOutPendingToolType0


T = TypeVar("T", bound="ApprovalOut")


@_attrs_define
class ApprovalOut:
    """One run waiting on a person (engine API C1): what it asks, where it
    asks it, and what silence will do. Read from the run's latest
    `awaiting_human` park. There is no approvals table, so the queue cannot
    drift from the runs it describes.

        Attributes:
            context (Union[None, str]):
            conversation_id (Union[None, str]):
            end_user_id (Union[None, str]):
            expires_at (Union[None, datetime.datetime]):
            flow_id (str):
            flow_name (str):
            headline (Union[None, str]):
            human_kind (Union[None, str]):
            metadata (Union['ApprovalOutMetadataType0', None]):
            node_id (Union[None, str]):
            on_timeout (Union[None, str]):
            parked_at (Union[None, datetime.datetime]):
            pending_tool (Union['ApprovalOutPendingToolType0', None]):
            run_id (str):
            subject (Union[None, str]):
    """

    context: Union[None, str]
    conversation_id: Union[None, str]
    end_user_id: Union[None, str]
    expires_at: Union[None, datetime.datetime]
    flow_id: str
    flow_name: str
    headline: Union[None, str]
    human_kind: Union[None, str]
    metadata: Union["ApprovalOutMetadataType0", None]
    node_id: Union[None, str]
    on_timeout: Union[None, str]
    parked_at: Union[None, datetime.datetime]
    pending_tool: Union["ApprovalOutPendingToolType0", None]
    run_id: str
    subject: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.approval_out_metadata_type_0 import ApprovalOutMetadataType0
        from ..models.approval_out_pending_tool_type_0 import ApprovalOutPendingToolType0

        context: Union[None, str]
        context = self.context

        conversation_id: Union[None, str]
        conversation_id = self.conversation_id

        end_user_id: Union[None, str]
        end_user_id = self.end_user_id

        expires_at: Union[None, str]
        if isinstance(self.expires_at, datetime.datetime):
            expires_at = self.expires_at.isoformat()
        else:
            expires_at = self.expires_at

        flow_id = self.flow_id

        flow_name = self.flow_name

        headline: Union[None, str]
        headline = self.headline

        human_kind: Union[None, str]
        human_kind = self.human_kind

        metadata: Union[None, dict[str, Any]]
        if isinstance(self.metadata, ApprovalOutMetadataType0):
            metadata = self.metadata.to_dict()
        else:
            metadata = self.metadata

        node_id: Union[None, str]
        node_id = self.node_id

        on_timeout: Union[None, str]
        on_timeout = self.on_timeout

        parked_at: Union[None, str]
        if isinstance(self.parked_at, datetime.datetime):
            parked_at = self.parked_at.isoformat()
        else:
            parked_at = self.parked_at

        pending_tool: Union[None, dict[str, Any]]
        if isinstance(self.pending_tool, ApprovalOutPendingToolType0):
            pending_tool = self.pending_tool.to_dict()
        else:
            pending_tool = self.pending_tool

        run_id = self.run_id

        subject: Union[None, str]
        subject = self.subject

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "context": context,
                "conversation_id": conversation_id,
                "end_user_id": end_user_id,
                "expires_at": expires_at,
                "flow_id": flow_id,
                "flow_name": flow_name,
                "headline": headline,
                "human_kind": human_kind,
                "metadata": metadata,
                "node_id": node_id,
                "on_timeout": on_timeout,
                "parked_at": parked_at,
                "pending_tool": pending_tool,
                "run_id": run_id,
                "subject": subject,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.approval_out_metadata_type_0 import ApprovalOutMetadataType0
        from ..models.approval_out_pending_tool_type_0 import ApprovalOutPendingToolType0

        d = dict(src_dict)

        def _parse_context(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        context = _parse_context(d.pop("context"))

        def _parse_conversation_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        conversation_id = _parse_conversation_id(d.pop("conversation_id"))

        def _parse_end_user_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        end_user_id = _parse_end_user_id(d.pop("end_user_id"))

        def _parse_expires_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_at_type_0 = isoparse(data)

                return expires_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        expires_at = _parse_expires_at(d.pop("expires_at"))

        flow_id = d.pop("flow_id")

        flow_name = d.pop("flow_name")

        def _parse_headline(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        headline = _parse_headline(d.pop("headline"))

        def _parse_human_kind(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        human_kind = _parse_human_kind(d.pop("human_kind"))

        def _parse_metadata(data: object) -> Union["ApprovalOutMetadataType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metadata_type_0 = ApprovalOutMetadataType0.from_dict(data)

                return metadata_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ApprovalOutMetadataType0", None], data)

        metadata = _parse_metadata(d.pop("metadata"))

        def _parse_node_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        node_id = _parse_node_id(d.pop("node_id"))

        def _parse_on_timeout(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        on_timeout = _parse_on_timeout(d.pop("on_timeout"))

        def _parse_parked_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                parked_at_type_0 = isoparse(data)

                return parked_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        parked_at = _parse_parked_at(d.pop("parked_at"))

        def _parse_pending_tool(data: object) -> Union["ApprovalOutPendingToolType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pending_tool_type_0 = ApprovalOutPendingToolType0.from_dict(data)

                return pending_tool_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ApprovalOutPendingToolType0", None], data)

        pending_tool = _parse_pending_tool(d.pop("pending_tool"))

        run_id = d.pop("run_id")

        def _parse_subject(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        subject = _parse_subject(d.pop("subject"))

        approval_out = cls(
            context=context,
            conversation_id=conversation_id,
            end_user_id=end_user_id,
            expires_at=expires_at,
            flow_id=flow_id,
            flow_name=flow_name,
            headline=headline,
            human_kind=human_kind,
            metadata=metadata,
            node_id=node_id,
            on_timeout=on_timeout,
            parked_at=parked_at,
            pending_tool=pending_tool,
            run_id=run_id,
            subject=subject,
        )

        approval_out.additional_properties = d
        return approval_out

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
