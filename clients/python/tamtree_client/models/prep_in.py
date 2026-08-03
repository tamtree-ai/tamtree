from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="PrepIn")


@_attrs_define
class PrepIn:
    """P7.3 (D-K14/D-K16) the `prep` block a KB (or one source) applies between
    parse and chunk. Every field defaulted, so `{}` means "prepare nothing" —
    which is what every knowledge base created before this says.

        Attributes:
            mode (Union[Unset, str]):  Default: 'none'.
            output (Union[Unset, str]):  Default: 'replace'.
            profile (Union[Unset, str]):  Default: ''.
            prompt (Union[Unset, str]):  Default: ''.
            redact (Union[Unset, bool]):  Default: False.
            script (Union[Unset, str]):  Default: ''.
    """

    mode: Union[Unset, str] = "none"
    output: Union[Unset, str] = "replace"
    profile: Union[Unset, str] = ""
    prompt: Union[Unset, str] = ""
    redact: Union[Unset, bool] = False
    script: Union[Unset, str] = ""

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        output = self.output

        profile = self.profile

        prompt = self.prompt

        redact = self.redact

        script = self.script

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if mode is not UNSET:
            field_dict["mode"] = mode
        if output is not UNSET:
            field_dict["output"] = output
        if profile is not UNSET:
            field_dict["profile"] = profile
        if prompt is not UNSET:
            field_dict["prompt"] = prompt
        if redact is not UNSET:
            field_dict["redact"] = redact
        if script is not UNSET:
            field_dict["script"] = script

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        mode = d.pop("mode", UNSET)

        output = d.pop("output", UNSET)

        profile = d.pop("profile", UNSET)

        prompt = d.pop("prompt", UNSET)

        redact = d.pop("redact", UNSET)

        script = d.pop("script", UNSET)

        prep_in = cls(
            mode=mode,
            output=output,
            profile=profile,
            prompt=prompt,
            redact=redact,
            script=script,
        )

        return prep_in
