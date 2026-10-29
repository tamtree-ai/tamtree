from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.slot_need_out import SlotNeedOut
    from ..models.template_install_out_bound import TemplateInstallOutBound
    from ..models.template_install_out_flows import TemplateInstallOutFlows


T = TypeVar("T", bound="TemplateInstallOut")


@_attrs_define
class TemplateInstallOut:
    """`installed: false` means nothing was written: some credential slot has
    no credential here yet. Hand each `needs_credentials[].setup_url` to a
    person, then call again with the new credentials in `bindings`.

        Attributes:
            bound (TemplateInstallOutBound):
            installed (bool):
            needs_credentials (list['SlotNeedOut']):
            flows (Union[Unset, TemplateInstallOutFlows]):
            install_id (Union[None, Unset, str]):
            updated (Union[Unset, list[str]]):
    """

    bound: "TemplateInstallOutBound"
    installed: bool
    needs_credentials: list["SlotNeedOut"]
    flows: Union[Unset, "TemplateInstallOutFlows"] = UNSET
    install_id: Union[None, Unset, str] = UNSET
    updated: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        bound = self.bound.to_dict()

        installed = self.installed

        needs_credentials = []
        for needs_credentials_item_data in self.needs_credentials:
            needs_credentials_item = needs_credentials_item_data.to_dict()
            needs_credentials.append(needs_credentials_item)

        flows: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.flows, Unset):
            flows = self.flows.to_dict()

        install_id: Union[None, Unset, str]
        if isinstance(self.install_id, Unset):
            install_id = UNSET
        else:
            install_id = self.install_id

        updated: Union[Unset, list[str]] = UNSET
        if not isinstance(self.updated, Unset):
            updated = self.updated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "bound": bound,
                "installed": installed,
                "needs_credentials": needs_credentials,
            }
        )
        if flows is not UNSET:
            field_dict["flows"] = flows
        if install_id is not UNSET:
            field_dict["install_id"] = install_id
        if updated is not UNSET:
            field_dict["updated"] = updated

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.slot_need_out import SlotNeedOut
        from ..models.template_install_out_bound import TemplateInstallOutBound
        from ..models.template_install_out_flows import TemplateInstallOutFlows

        d = dict(src_dict)
        bound = TemplateInstallOutBound.from_dict(d.pop("bound"))

        installed = d.pop("installed")

        needs_credentials = []
        _needs_credentials = d.pop("needs_credentials")
        for needs_credentials_item_data in _needs_credentials:
            needs_credentials_item = SlotNeedOut.from_dict(needs_credentials_item_data)

            needs_credentials.append(needs_credentials_item)

        _flows = d.pop("flows", UNSET)
        flows: Union[Unset, TemplateInstallOutFlows]
        if isinstance(_flows, Unset):
            flows = UNSET
        else:
            flows = TemplateInstallOutFlows.from_dict(_flows)

        def _parse_install_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        install_id = _parse_install_id(d.pop("install_id", UNSET))

        updated = cast(list[str], d.pop("updated", UNSET))

        template_install_out = cls(
            bound=bound,
            installed=installed,
            needs_credentials=needs_credentials,
            flows=flows,
            install_id=install_id,
            updated=updated,
        )

        template_install_out.additional_properties = d
        return template_install_out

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
