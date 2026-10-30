from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.run_flow_in_input_type_0 import RunFlowInInputType0
    from ..models.run_flow_in_metadata_type_0 import RunFlowInMetadataType0


T = TypeVar("T", bound="RunFlowIn")


@_attrs_define
class RunFlowIn:
    """Optional run body: `input` is the payload the flow's trigger node
    receives, exactly as the webhook ingress and the MCP `run_flow` tool stage
    theirs (§17.1 — one item on `main`, the object as its `json`).

    Wrapped rather than posted bare so the body has somewhere to grow, and
    `extra="forbid"` so a caller who posts their payload *unwrapped* is told to
    wrap it. Ignoring the extra keys instead would start the run with an empty
    trigger and report success, which is the failure this endpoint had before:
    the body was read by nobody at all.

        Attributes:
            end_user_ref (Union[None, Unset, str]):
            input_ (Union['RunFlowInInputType0', None, Unset]):
            metadata (Union['RunFlowInMetadataType0', None, Unset]):
            wait (Union[Unset, bool]):  Default: True.
    """

    end_user_ref: Union[None, Unset, str] = UNSET
    input_: Union["RunFlowInInputType0", None, Unset] = UNSET
    metadata: Union["RunFlowInMetadataType0", None, Unset] = UNSET
    wait: Union[Unset, bool] = True

    def to_dict(self) -> dict[str, Any]:
        from ..models.run_flow_in_input_type_0 import RunFlowInInputType0
        from ..models.run_flow_in_metadata_type_0 import RunFlowInMetadataType0

        end_user_ref: Union[None, Unset, str]
        if isinstance(self.end_user_ref, Unset):
            end_user_ref = UNSET
        else:
            end_user_ref = self.end_user_ref

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, RunFlowInInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        metadata: Union[None, Unset, dict[str, Any]]
        if isinstance(self.metadata, Unset):
            metadata = UNSET
        elif isinstance(self.metadata, RunFlowInMetadataType0):
            metadata = self.metadata.to_dict()
        else:
            metadata = self.metadata

        wait = self.wait

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if end_user_ref is not UNSET:
            field_dict["end_user_ref"] = end_user_ref
        if input_ is not UNSET:
            field_dict["input"] = input_
        if metadata is not UNSET:
            field_dict["metadata"] = metadata
        if wait is not UNSET:
            field_dict["wait"] = wait

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_flow_in_input_type_0 import RunFlowInInputType0
        from ..models.run_flow_in_metadata_type_0 import RunFlowInMetadataType0

        d = dict(src_dict)

        def _parse_end_user_ref(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        end_user_ref = _parse_end_user_ref(d.pop("end_user_ref", UNSET))

        def _parse_input_(data: object) -> Union["RunFlowInInputType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                input_type_0 = RunFlowInInputType0.from_dict(data)

                return input_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RunFlowInInputType0", None, Unset], data)

        input_ = _parse_input_(d.pop("input", UNSET))

        def _parse_metadata(data: object) -> Union["RunFlowInMetadataType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metadata_type_0 = RunFlowInMetadataType0.from_dict(data)

                return metadata_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RunFlowInMetadataType0", None, Unset], data)

        metadata = _parse_metadata(d.pop("metadata", UNSET))

        wait = d.pop("wait", UNSET)

        run_flow_in = cls(
            end_user_ref=end_user_ref,
            input_=input_,
            metadata=metadata,
            wait=wait,
        )

        return run_flow_in
