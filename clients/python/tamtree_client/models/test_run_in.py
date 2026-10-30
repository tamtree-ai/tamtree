from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.test_run_in_input_type_0 import TestRunInInputType0


T = TypeVar("T", bound="TestRunIn")


@_attrs_define
class TestRunIn:
    """A test run of the draft (overview §5a). **Dry run by default**: every
    side-effecting step — an upload, a post, an HTTP write, a cloud render —
    builds its request and skips the call unless it is named in
    `allow_side_effects`. So a test on production can never post publicly or
    spend on a render by accident.

        Attributes:
            allow_side_effects (Union[Unset, list[str]]):
            case_id (Union[None, Unset, str]):
            dry_run (Union[Unset, bool]):  Default: True.
            input_ (Union['TestRunInInputType0', None, Unset]):
            source_run_id (Union[None, Unset, str]):
            stop_after (Union[None, Unset, str]):
    """

    allow_side_effects: Union[Unset, list[str]] = UNSET
    case_id: Union[None, Unset, str] = UNSET
    dry_run: Union[Unset, bool] = True
    input_: Union["TestRunInInputType0", None, Unset] = UNSET
    source_run_id: Union[None, Unset, str] = UNSET
    stop_after: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.test_run_in_input_type_0 import TestRunInInputType0

        allow_side_effects: Union[Unset, list[str]] = UNSET
        if not isinstance(self.allow_side_effects, Unset):
            allow_side_effects = self.allow_side_effects

        case_id: Union[None, Unset, str]
        if isinstance(self.case_id, Unset):
            case_id = UNSET
        else:
            case_id = self.case_id

        dry_run = self.dry_run

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, TestRunInInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        source_run_id: Union[None, Unset, str]
        if isinstance(self.source_run_id, Unset):
            source_run_id = UNSET
        else:
            source_run_id = self.source_run_id

        stop_after: Union[None, Unset, str]
        if isinstance(self.stop_after, Unset):
            stop_after = UNSET
        else:
            stop_after = self.stop_after

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if allow_side_effects is not UNSET:
            field_dict["allow_side_effects"] = allow_side_effects
        if case_id is not UNSET:
            field_dict["case_id"] = case_id
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run
        if input_ is not UNSET:
            field_dict["input"] = input_
        if source_run_id is not UNSET:
            field_dict["source_run_id"] = source_run_id
        if stop_after is not UNSET:
            field_dict["stop_after"] = stop_after

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.test_run_in_input_type_0 import TestRunInInputType0

        d = dict(src_dict)
        allow_side_effects = cast(list[str], d.pop("allow_side_effects", UNSET))

        def _parse_case_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        case_id = _parse_case_id(d.pop("case_id", UNSET))

        dry_run = d.pop("dry_run", UNSET)

        def _parse_input_(data: object) -> Union["TestRunInInputType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                input_type_0 = TestRunInInputType0.from_dict(data)

                return input_type_0
            except:  # noqa: E722
                pass
            return cast(Union["TestRunInInputType0", None, Unset], data)

        input_ = _parse_input_(d.pop("input", UNSET))

        def _parse_source_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source_run_id = _parse_source_run_id(d.pop("source_run_id", UNSET))

        def _parse_stop_after(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        stop_after = _parse_stop_after(d.pop("stop_after", UNSET))

        test_run_in = cls(
            allow_side_effects=allow_side_effects,
            case_id=case_id,
            dry_run=dry_run,
            input_=input_,
            source_run_id=source_run_id,
            stop_after=stop_after,
        )

        return test_run_in
