from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.seed_from_attempt_inputs_type_0 import SeedFromAttemptInputsType0
    from ..models.seed_from_attempt_mocks_type_0 import SeedFromAttemptMocksType0
    from ..models.seed_from_attempt_output import SeedFromAttemptOutput
    from ..models.seed_from_attempt_sent_type_0 import SeedFromAttemptSentType0
    from ..models.seed_from_attempt_variables import SeedFromAttemptVariables


T = TypeVar("T", bound="SeedFromAttempt")


@_attrs_define
class SeedFromAttempt:
    """2.6 (D11): a case from an ephemeral bench attempt, which has no run.

    Attributes:
        node_id (str):
        assertions (Union[None, Unset, list[Any]]):
        case_id (Union[None, Unset, str]):
        inputs (Union['SeedFromAttemptInputsType0', None, Unset]):
        mocks (Union['SeedFromAttemptMocksType0', None, Unset]):
        name (Union[Unset, str]):  Default: ''.
        output (Union[Unset, SeedFromAttemptOutput]):
        sent (Union['SeedFromAttemptSentType0', None, Unset]):
        status (Union[Unset, str]):  Default: 'succeeded'.
        suggest_checks (Union[Unset, bool]):  Default: False.
        variables (Union[Unset, SeedFromAttemptVariables]):
    """

    node_id: str
    assertions: Union[None, Unset, list[Any]] = UNSET
    case_id: Union[None, Unset, str] = UNSET
    inputs: Union["SeedFromAttemptInputsType0", None, Unset] = UNSET
    mocks: Union["SeedFromAttemptMocksType0", None, Unset] = UNSET
    name: Union[Unset, str] = ""
    output: Union[Unset, "SeedFromAttemptOutput"] = UNSET
    sent: Union["SeedFromAttemptSentType0", None, Unset] = UNSET
    status: Union[Unset, str] = "succeeded"
    suggest_checks: Union[Unset, bool] = False
    variables: Union[Unset, "SeedFromAttemptVariables"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.seed_from_attempt_inputs_type_0 import SeedFromAttemptInputsType0
        from ..models.seed_from_attempt_mocks_type_0 import SeedFromAttemptMocksType0
        from ..models.seed_from_attempt_sent_type_0 import SeedFromAttemptSentType0

        node_id = self.node_id

        assertions: Union[None, Unset, list[Any]]
        if isinstance(self.assertions, Unset):
            assertions = UNSET
        elif isinstance(self.assertions, list):
            assertions = self.assertions

        else:
            assertions = self.assertions

        case_id: Union[None, Unset, str]
        if isinstance(self.case_id, Unset):
            case_id = UNSET
        else:
            case_id = self.case_id

        inputs: Union[None, Unset, dict[str, Any]]
        if isinstance(self.inputs, Unset):
            inputs = UNSET
        elif isinstance(self.inputs, SeedFromAttemptInputsType0):
            inputs = self.inputs.to_dict()
        else:
            inputs = self.inputs

        mocks: Union[None, Unset, dict[str, Any]]
        if isinstance(self.mocks, Unset):
            mocks = UNSET
        elif isinstance(self.mocks, SeedFromAttemptMocksType0):
            mocks = self.mocks.to_dict()
        else:
            mocks = self.mocks

        name = self.name

        output: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.output, Unset):
            output = self.output.to_dict()

        sent: Union[None, Unset, dict[str, Any]]
        if isinstance(self.sent, Unset):
            sent = UNSET
        elif isinstance(self.sent, SeedFromAttemptSentType0):
            sent = self.sent.to_dict()
        else:
            sent = self.sent

        status = self.status

        suggest_checks = self.suggest_checks

        variables: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.variables, Unset):
            variables = self.variables.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
            }
        )
        if assertions is not UNSET:
            field_dict["assertions"] = assertions
        if case_id is not UNSET:
            field_dict["case_id"] = case_id
        if inputs is not UNSET:
            field_dict["inputs"] = inputs
        if mocks is not UNSET:
            field_dict["mocks"] = mocks
        if name is not UNSET:
            field_dict["name"] = name
        if output is not UNSET:
            field_dict["output"] = output
        if sent is not UNSET:
            field_dict["sent"] = sent
        if status is not UNSET:
            field_dict["status"] = status
        if suggest_checks is not UNSET:
            field_dict["suggest_checks"] = suggest_checks
        if variables is not UNSET:
            field_dict["variables"] = variables

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.seed_from_attempt_inputs_type_0 import SeedFromAttemptInputsType0
        from ..models.seed_from_attempt_mocks_type_0 import SeedFromAttemptMocksType0
        from ..models.seed_from_attempt_output import SeedFromAttemptOutput
        from ..models.seed_from_attempt_sent_type_0 import SeedFromAttemptSentType0
        from ..models.seed_from_attempt_variables import SeedFromAttemptVariables

        d = dict(src_dict)
        node_id = d.pop("node_id")

        def _parse_assertions(data: object) -> Union[None, Unset, list[Any]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                assertions_type_0 = cast(list[Any], data)

                return assertions_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[Any]], data)

        assertions = _parse_assertions(d.pop("assertions", UNSET))

        def _parse_case_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        case_id = _parse_case_id(d.pop("case_id", UNSET))

        def _parse_inputs(data: object) -> Union["SeedFromAttemptInputsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                inputs_type_0 = SeedFromAttemptInputsType0.from_dict(data)

                return inputs_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SeedFromAttemptInputsType0", None, Unset], data)

        inputs = _parse_inputs(d.pop("inputs", UNSET))

        def _parse_mocks(data: object) -> Union["SeedFromAttemptMocksType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                mocks_type_0 = SeedFromAttemptMocksType0.from_dict(data)

                return mocks_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SeedFromAttemptMocksType0", None, Unset], data)

        mocks = _parse_mocks(d.pop("mocks", UNSET))

        name = d.pop("name", UNSET)

        _output = d.pop("output", UNSET)
        output: Union[Unset, SeedFromAttemptOutput]
        if isinstance(_output, Unset):
            output = UNSET
        else:
            output = SeedFromAttemptOutput.from_dict(_output)

        def _parse_sent(data: object) -> Union["SeedFromAttemptSentType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sent_type_0 = SeedFromAttemptSentType0.from_dict(data)

                return sent_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SeedFromAttemptSentType0", None, Unset], data)

        sent = _parse_sent(d.pop("sent", UNSET))

        status = d.pop("status", UNSET)

        suggest_checks = d.pop("suggest_checks", UNSET)

        _variables = d.pop("variables", UNSET)
        variables: Union[Unset, SeedFromAttemptVariables]
        if isinstance(_variables, Unset):
            variables = UNSET
        else:
            variables = SeedFromAttemptVariables.from_dict(_variables)

        seed_from_attempt = cls(
            node_id=node_id,
            assertions=assertions,
            case_id=case_id,
            inputs=inputs,
            mocks=mocks,
            name=name,
            output=output,
            sent=sent,
            status=status,
            suggest_checks=suggest_checks,
            variables=variables,
        )

        seed_from_attempt.additional_properties = d
        return seed_from_attempt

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
