from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CodeGenIn")


@_attrs_define
class CodeGenIn:
    """
    Attributes:
        prompt (str):
        current_code (Union[None, Unset, str]):
        error (Union[None, Unset, str]):
        language (Union[Unset, str]):  Default: 'python'.
        logs (Union[Unset, list[str]]):
        mode (Union[Unset, str]):  Default: 'write'.
        model_profile (Union[None, Unset, str]):
    """

    prompt: str
    current_code: Union[None, Unset, str] = UNSET
    error: Union[None, Unset, str] = UNSET
    language: Union[Unset, str] = "python"
    logs: Union[Unset, list[str]] = UNSET
    mode: Union[Unset, str] = "write"
    model_profile: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        prompt = self.prompt

        current_code: Union[None, Unset, str]
        if isinstance(self.current_code, Unset):
            current_code = UNSET
        else:
            current_code = self.current_code

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        language = self.language

        logs: Union[Unset, list[str]] = UNSET
        if not isinstance(self.logs, Unset):
            logs = self.logs

        mode = self.mode

        model_profile: Union[None, Unset, str]
        if isinstance(self.model_profile, Unset):
            model_profile = UNSET
        else:
            model_profile = self.model_profile

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "prompt": prompt,
            }
        )
        if current_code is not UNSET:
            field_dict["current_code"] = current_code
        if error is not UNSET:
            field_dict["error"] = error
        if language is not UNSET:
            field_dict["language"] = language
        if logs is not UNSET:
            field_dict["logs"] = logs
        if mode is not UNSET:
            field_dict["mode"] = mode
        if model_profile is not UNSET:
            field_dict["model_profile"] = model_profile

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        prompt = d.pop("prompt")

        def _parse_current_code(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        current_code = _parse_current_code(d.pop("current_code", UNSET))

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        language = d.pop("language", UNSET)

        logs = cast(list[str], d.pop("logs", UNSET))

        mode = d.pop("mode", UNSET)

        def _parse_model_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile = _parse_model_profile(d.pop("model_profile", UNSET))

        code_gen_in = cls(
            prompt=prompt,
            current_code=current_code,
            error=error,
            language=language,
            logs=logs,
            mode=mode,
            model_profile=model_profile,
        )

        code_gen_in.additional_properties = d
        return code_gen_in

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
