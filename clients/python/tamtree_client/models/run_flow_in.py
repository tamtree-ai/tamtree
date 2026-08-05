from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.run_flow_in_input_type_0 import RunFlowInInputType0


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
            input_ (Union['RunFlowInInputType0', None, Unset]):
    """

    input_: Union["RunFlowInInputType0", None, Unset] = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.run_flow_in_input_type_0 import RunFlowInInputType0

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, RunFlowInInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if input_ is not UNSET:
            field_dict["input"] = input_

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_flow_in_input_type_0 import RunFlowInInputType0

        d = dict(src_dict)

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

        run_flow_in = cls(
            input_=input_,
        )

        return run_flow_in
