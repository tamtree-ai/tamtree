from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.credential_setup_step_action_type_0 import CredentialSetupStepActionType0
from ..models.credential_setup_step_done_when_type_0 import CredentialSetupStepDoneWhenType0
from ..models.credential_setup_step_stage import CredentialSetupStepStage
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.command_block import CommandBlock
    from ..models.download_block import DownloadBlock
    from ..models.howto_block import HowtoBlock
    from ..models.link_block import LinkBlock
    from ..models.notice_block import NoticeBlock
    from ..models.setup_choice import SetupChoice
    from ..models.text_block import TextBlock
    from ..models.value_block import ValueBlock


T = TypeVar("T", bound="CredentialSetupStep")


@_attrs_define
class CredentialSetupStep:
    """One step of a credential's setup.

    `done_when` decides what `setup_pending` reports. Left unset it follows from
    the step: `authorized` for an `authorize` action, `fields` when the step
    collects any, otherwise `never` — guidance and test steps never hold setup
    open.

        Attributes:
            id (str):
            title (str):
            action (Union[CredentialSetupStepActionType0, None, Unset]):
            blocks (Union[Unset, list[Union['CommandBlock', 'DownloadBlock', 'HowtoBlock', 'LinkBlock', 'NoticeBlock',
                'TextBlock', 'ValueBlock']]]):
            choice (Union['SetupChoice', None, Unset]):
            description (Union[None, Unset, str]):
            done_when (Union[CredentialSetupStepDoneWhenType0, None, Unset]):
            fields (Union[Unset, list[str]]):
            provider (Union[None, Unset, str]):
            stage (Union[Unset, CredentialSetupStepStage]):  Default: CredentialSetupStepStage.SETUP.
    """

    id: str
    title: str
    action: Union[CredentialSetupStepActionType0, None, Unset] = UNSET
    blocks: Union[
        Unset,
        list[
            Union["CommandBlock", "DownloadBlock", "HowtoBlock", "LinkBlock", "NoticeBlock", "TextBlock", "ValueBlock"]
        ],
    ] = UNSET
    choice: Union["SetupChoice", None, Unset] = UNSET
    description: Union[None, Unset, str] = UNSET
    done_when: Union[CredentialSetupStepDoneWhenType0, None, Unset] = UNSET
    fields: Union[Unset, list[str]] = UNSET
    provider: Union[None, Unset, str] = UNSET
    stage: Union[Unset, CredentialSetupStepStage] = CredentialSetupStepStage.SETUP

    def to_dict(self) -> dict[str, Any]:
        from ..models.command_block import CommandBlock
        from ..models.download_block import DownloadBlock
        from ..models.link_block import LinkBlock
        from ..models.notice_block import NoticeBlock
        from ..models.setup_choice import SetupChoice
        from ..models.text_block import TextBlock
        from ..models.value_block import ValueBlock

        id = self.id

        title = self.title

        action: Union[None, Unset, str]
        if isinstance(self.action, Unset):
            action = UNSET
        elif isinstance(self.action, CredentialSetupStepActionType0):
            action = self.action.value
        else:
            action = self.action

        blocks: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.blocks, Unset):
            blocks = []
            for blocks_item_data in self.blocks:
                blocks_item: dict[str, Any]
                if isinstance(blocks_item_data, TextBlock):
                    blocks_item = blocks_item_data.to_dict()
                elif isinstance(blocks_item_data, ValueBlock):
                    blocks_item = blocks_item_data.to_dict()
                elif isinstance(blocks_item_data, CommandBlock):
                    blocks_item = blocks_item_data.to_dict()
                elif isinstance(blocks_item_data, LinkBlock):
                    blocks_item = blocks_item_data.to_dict()
                elif isinstance(blocks_item_data, DownloadBlock):
                    blocks_item = blocks_item_data.to_dict()
                elif isinstance(blocks_item_data, NoticeBlock):
                    blocks_item = blocks_item_data.to_dict()
                else:
                    blocks_item = blocks_item_data.to_dict()

                blocks.append(blocks_item)

        choice: Union[None, Unset, dict[str, Any]]
        if isinstance(self.choice, Unset):
            choice = UNSET
        elif isinstance(self.choice, SetupChoice):
            choice = self.choice.to_dict()
        else:
            choice = self.choice

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        done_when: Union[None, Unset, str]
        if isinstance(self.done_when, Unset):
            done_when = UNSET
        elif isinstance(self.done_when, CredentialSetupStepDoneWhenType0):
            done_when = self.done_when.value
        else:
            done_when = self.done_when

        fields: Union[Unset, list[str]] = UNSET
        if not isinstance(self.fields, Unset):
            fields = self.fields

        provider: Union[None, Unset, str]
        if isinstance(self.provider, Unset):
            provider = UNSET
        else:
            provider = self.provider

        stage: Union[Unset, str] = UNSET
        if not isinstance(self.stage, Unset):
            stage = self.stage.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "title": title,
            }
        )
        if action is not UNSET:
            field_dict["action"] = action
        if blocks is not UNSET:
            field_dict["blocks"] = blocks
        if choice is not UNSET:
            field_dict["choice"] = choice
        if description is not UNSET:
            field_dict["description"] = description
        if done_when is not UNSET:
            field_dict["done_when"] = done_when
        if fields is not UNSET:
            field_dict["fields"] = fields
        if provider is not UNSET:
            field_dict["provider"] = provider
        if stage is not UNSET:
            field_dict["stage"] = stage

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.command_block import CommandBlock
        from ..models.download_block import DownloadBlock
        from ..models.howto_block import HowtoBlock
        from ..models.link_block import LinkBlock
        from ..models.notice_block import NoticeBlock
        from ..models.setup_choice import SetupChoice
        from ..models.text_block import TextBlock
        from ..models.value_block import ValueBlock

        d = dict(src_dict)
        id = d.pop("id")

        title = d.pop("title")

        def _parse_action(data: object) -> Union[CredentialSetupStepActionType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                action_type_0 = CredentialSetupStepActionType0(data)

                return action_type_0
            except:  # noqa: E722
                pass
            return cast(Union[CredentialSetupStepActionType0, None, Unset], data)

        action = _parse_action(d.pop("action", UNSET))

        blocks = []
        _blocks = d.pop("blocks", UNSET)
        for blocks_item_data in _blocks or []:

            def _parse_blocks_item(
                data: object,
            ) -> Union[
                "CommandBlock", "DownloadBlock", "HowtoBlock", "LinkBlock", "NoticeBlock", "TextBlock", "ValueBlock"
            ]:
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_0 = TextBlock.from_dict(data)

                    return blocks_item_type_0
                except:  # noqa: E722
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_1 = ValueBlock.from_dict(data)

                    return blocks_item_type_1
                except:  # noqa: E722
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_2 = CommandBlock.from_dict(data)

                    return blocks_item_type_2
                except:  # noqa: E722
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_3 = LinkBlock.from_dict(data)

                    return blocks_item_type_3
                except:  # noqa: E722
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_4 = DownloadBlock.from_dict(data)

                    return blocks_item_type_4
                except:  # noqa: E722
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    blocks_item_type_5 = NoticeBlock.from_dict(data)

                    return blocks_item_type_5
                except:  # noqa: E722
                    pass
                if not isinstance(data, dict):
                    raise TypeError()
                blocks_item_type_6 = HowtoBlock.from_dict(data)

                return blocks_item_type_6

            blocks_item = _parse_blocks_item(blocks_item_data)

            blocks.append(blocks_item)

        def _parse_choice(data: object) -> Union["SetupChoice", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                choice_type_0 = SetupChoice.from_dict(data)

                return choice_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SetupChoice", None, Unset], data)

        choice = _parse_choice(d.pop("choice", UNSET))

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_done_when(data: object) -> Union[CredentialSetupStepDoneWhenType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                done_when_type_0 = CredentialSetupStepDoneWhenType0(data)

                return done_when_type_0
            except:  # noqa: E722
                pass
            return cast(Union[CredentialSetupStepDoneWhenType0, None, Unset], data)

        done_when = _parse_done_when(d.pop("done_when", UNSET))

        fields = cast(list[str], d.pop("fields", UNSET))

        def _parse_provider(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        provider = _parse_provider(d.pop("provider", UNSET))

        _stage = d.pop("stage", UNSET)
        stage: Union[Unset, CredentialSetupStepStage]
        if isinstance(_stage, Unset):
            stage = UNSET
        else:
            stage = CredentialSetupStepStage(_stage)

        credential_setup_step = cls(
            id=id,
            title=title,
            action=action,
            blocks=blocks,
            choice=choice,
            description=description,
            done_when=done_when,
            fields=fields,
            provider=provider,
            stage=stage,
        )

        return credential_setup_step
