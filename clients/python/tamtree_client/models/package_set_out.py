from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.package_set_out_status import PackageSetOutStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.package_out import PackageOut


T = TypeVar("T", bound="PackageSetOut")


@_attrs_define
class PackageSetOut:
    """A Code node's package set and where its resolution got to.

    `status` drives the editor's chip: still working, ready, or failed with a
    reason the author can act on.

        Attributes:
            language (str):
            node_id (str):
            status (PackageSetOutStatus):
            error (Union[None, Unset, str]):
            packages (Union[Unset, list['PackageOut']]):
    """

    language: str
    node_id: str
    status: PackageSetOutStatus
    error: Union[None, Unset, str] = UNSET
    packages: Union[Unset, list["PackageOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        language = self.language

        node_id = self.node_id

        status = self.status.value

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        packages: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.packages, Unset):
            packages = []
            for packages_item_data in self.packages:
                packages_item = packages_item_data.to_dict()
                packages.append(packages_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "language": language,
                "node_id": node_id,
                "status": status,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if packages is not UNSET:
            field_dict["packages"] = packages

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.package_out import PackageOut

        d = dict(src_dict)
        language = d.pop("language")

        node_id = d.pop("node_id")

        status = PackageSetOutStatus(d.pop("status"))

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        packages = []
        _packages = d.pop("packages", UNSET)
        for packages_item_data in _packages or []:
            packages_item = PackageOut.from_dict(packages_item_data)

            packages.append(packages_item)

        package_set_out = cls(
            language=language,
            node_id=node_id,
            status=status,
            error=error,
            packages=packages,
        )

        package_set_out.additional_properties = d
        return package_set_out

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
