from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.preferences_start_page import PreferencesStartPage
from ..models.preferences_theme_type_0 import PreferencesThemeType0
from ..models.preferences_time_format import PreferencesTimeFormat
from ..types import UNSET, Unset

T = TypeVar("T", bound="Preferences")


@_attrs_define
class Preferences:
    """Per-account look-and-feel choices. `extra="forbid"` so a typo'd key is
    a 422, not a silently stored no-op.

        Attributes:
            notifications_enabled (Union[Unset, bool]):  Default: True.
            notify_approvals (Union[Unset, bool]):  Default: True.
            notify_run_failures (Union[Unset, bool]):  Default: True.
            start_page (Union[Unset, PreferencesStartPage]):  Default: PreferencesStartPage.DASHBOARD.
            theme (Union[None, PreferencesThemeType0, Unset]):
            time_format (Union[Unset, PreferencesTimeFormat]):  Default: PreferencesTimeFormat.AUTO.
    """

    notifications_enabled: Union[Unset, bool] = True
    notify_approvals: Union[Unset, bool] = True
    notify_run_failures: Union[Unset, bool] = True
    start_page: Union[Unset, PreferencesStartPage] = PreferencesStartPage.DASHBOARD
    theme: Union[None, PreferencesThemeType0, Unset] = UNSET
    time_format: Union[Unset, PreferencesTimeFormat] = PreferencesTimeFormat.AUTO

    def to_dict(self) -> dict[str, Any]:
        notifications_enabled = self.notifications_enabled

        notify_approvals = self.notify_approvals

        notify_run_failures = self.notify_run_failures

        start_page: Union[Unset, str] = UNSET
        if not isinstance(self.start_page, Unset):
            start_page = self.start_page.value

        theme: Union[None, Unset, str]
        if isinstance(self.theme, Unset):
            theme = UNSET
        elif isinstance(self.theme, PreferencesThemeType0):
            theme = self.theme.value
        else:
            theme = self.theme

        time_format: Union[Unset, str] = UNSET
        if not isinstance(self.time_format, Unset):
            time_format = self.time_format.value

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if notifications_enabled is not UNSET:
            field_dict["notifications_enabled"] = notifications_enabled
        if notify_approvals is not UNSET:
            field_dict["notify_approvals"] = notify_approvals
        if notify_run_failures is not UNSET:
            field_dict["notify_run_failures"] = notify_run_failures
        if start_page is not UNSET:
            field_dict["start_page"] = start_page
        if theme is not UNSET:
            field_dict["theme"] = theme
        if time_format is not UNSET:
            field_dict["time_format"] = time_format

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        notifications_enabled = d.pop("notifications_enabled", UNSET)

        notify_approvals = d.pop("notify_approvals", UNSET)

        notify_run_failures = d.pop("notify_run_failures", UNSET)

        _start_page = d.pop("start_page", UNSET)
        start_page: Union[Unset, PreferencesStartPage]
        if isinstance(_start_page, Unset):
            start_page = UNSET
        else:
            start_page = PreferencesStartPage(_start_page)

        def _parse_theme(data: object) -> Union[None, PreferencesThemeType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                theme_type_0 = PreferencesThemeType0(data)

                return theme_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, PreferencesThemeType0, Unset], data)

        theme = _parse_theme(d.pop("theme", UNSET))

        _time_format = d.pop("time_format", UNSET)
        time_format: Union[Unset, PreferencesTimeFormat]
        if isinstance(_time_format, Unset):
            time_format = UNSET
        else:
            time_format = PreferencesTimeFormat(_time_format)

        preferences = cls(
            notifications_enabled=notifications_enabled,
            notify_approvals=notify_approvals,
            notify_run_failures=notify_run_failures,
            start_page=start_page,
            theme=theme,
            time_format=time_format,
        )

        return preferences
