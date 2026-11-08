from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="TurnRetryAccepted")


@_attrs_define
class TurnRetryAccepted:
    """`run_id` is the new run that resumes the failed turn.

    Attributes:
        replay_of_run_id (str):
        run_id (str):
    """

    replay_of_run_id: str
    run_id: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        replay_of_run_id = self.replay_of_run_id

        run_id = self.run_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "replay_of_run_id": replay_of_run_id,
                "run_id": run_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        replay_of_run_id = d.pop("replay_of_run_id")

        run_id = d.pop("run_id")

        turn_retry_accepted = cls(
            replay_of_run_id=replay_of_run_id,
            run_id=run_id,
        )

        turn_retry_accepted.additional_properties = d
        return turn_retry_accepted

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
