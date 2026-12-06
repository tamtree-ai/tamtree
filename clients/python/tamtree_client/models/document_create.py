from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.document_create_on_duplicate import DocumentCreateOnDuplicate
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.document_create_config import DocumentCreateConfig
    from ..models.field_map_in import FieldMapIn


T = TypeVar("T", bound="DocumentCreate")


@_attrs_define
class DocumentCreate:
    """
    Attributes:
        source_kind (str):
        asset_id (Union[None, Unset, str]):
        config (Union[Unset, DocumentCreateConfig]):
        content_base64 (Union[None, Unset, str]):
        content_selector (Union[Unset, str]):  Default: ''.
        credential_id (Union[Unset, str]):  Default: ''.
        exclude_selectors (Union[Unset, list[str]]):
        field_map (Union['FieldMapIn', None, Unset]):
        filename (Union[Unset, str]):  Default: ''.
        glob (Union[Unset, str]):  Default: ''.
        max_pages (Union[None, Unset, int]):
        mime_allowlist (Union[Unset, list[str]]):
        mime_type (Union[Unset, str]):  Default: 'text/plain'.
        on_duplicate (Union[Unset, DocumentCreateOnDuplicate]):  Default: DocumentCreateOnDuplicate.ASK.
        path (Union[Unset, str]):  Default: ''.
        tags (Union[Unset, list[str]]):
        text (Union[None, Unset, str]):
        title (Union[Unset, str]):  Default: ''.
        url (Union[None, Unset, str]):
        use_sitemap (Union[Unset, bool]):  Default: True.
    """

    source_kind: str
    asset_id: Union[None, Unset, str] = UNSET
    config: Union[Unset, "DocumentCreateConfig"] = UNSET
    content_base64: Union[None, Unset, str] = UNSET
    content_selector: Union[Unset, str] = ""
    credential_id: Union[Unset, str] = ""
    exclude_selectors: Union[Unset, list[str]] = UNSET
    field_map: Union["FieldMapIn", None, Unset] = UNSET
    filename: Union[Unset, str] = ""
    glob: Union[Unset, str] = ""
    max_pages: Union[None, Unset, int] = UNSET
    mime_allowlist: Union[Unset, list[str]] = UNSET
    mime_type: Union[Unset, str] = "text/plain"
    on_duplicate: Union[Unset, DocumentCreateOnDuplicate] = DocumentCreateOnDuplicate.ASK
    path: Union[Unset, str] = ""
    tags: Union[Unset, list[str]] = UNSET
    text: Union[None, Unset, str] = UNSET
    title: Union[Unset, str] = ""
    url: Union[None, Unset, str] = UNSET
    use_sitemap: Union[Unset, bool] = True
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.field_map_in import FieldMapIn

        source_kind = self.source_kind

        asset_id: Union[None, Unset, str]
        if isinstance(self.asset_id, Unset):
            asset_id = UNSET
        else:
            asset_id = self.asset_id

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        content_base64: Union[None, Unset, str]
        if isinstance(self.content_base64, Unset):
            content_base64 = UNSET
        else:
            content_base64 = self.content_base64

        content_selector = self.content_selector

        credential_id = self.credential_id

        exclude_selectors: Union[Unset, list[str]] = UNSET
        if not isinstance(self.exclude_selectors, Unset):
            exclude_selectors = self.exclude_selectors

        field_map: Union[None, Unset, dict[str, Any]]
        if isinstance(self.field_map, Unset):
            field_map = UNSET
        elif isinstance(self.field_map, FieldMapIn):
            field_map = self.field_map.to_dict()
        else:
            field_map = self.field_map

        filename = self.filename

        glob = self.glob

        max_pages: Union[None, Unset, int]
        if isinstance(self.max_pages, Unset):
            max_pages = UNSET
        else:
            max_pages = self.max_pages

        mime_allowlist: Union[Unset, list[str]] = UNSET
        if not isinstance(self.mime_allowlist, Unset):
            mime_allowlist = self.mime_allowlist

        mime_type = self.mime_type

        on_duplicate: Union[Unset, str] = UNSET
        if not isinstance(self.on_duplicate, Unset):
            on_duplicate = self.on_duplicate.value

        path = self.path

        tags: Union[Unset, list[str]] = UNSET
        if not isinstance(self.tags, Unset):
            tags = self.tags

        text: Union[None, Unset, str]
        if isinstance(self.text, Unset):
            text = UNSET
        else:
            text = self.text

        title = self.title

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        use_sitemap = self.use_sitemap

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "source_kind": source_kind,
            }
        )
        if asset_id is not UNSET:
            field_dict["asset_id"] = asset_id
        if config is not UNSET:
            field_dict["config"] = config
        if content_base64 is not UNSET:
            field_dict["content_base64"] = content_base64
        if content_selector is not UNSET:
            field_dict["content_selector"] = content_selector
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if exclude_selectors is not UNSET:
            field_dict["exclude_selectors"] = exclude_selectors
        if field_map is not UNSET:
            field_dict["field_map"] = field_map
        if filename is not UNSET:
            field_dict["filename"] = filename
        if glob is not UNSET:
            field_dict["glob"] = glob
        if max_pages is not UNSET:
            field_dict["max_pages"] = max_pages
        if mime_allowlist is not UNSET:
            field_dict["mime_allowlist"] = mime_allowlist
        if mime_type is not UNSET:
            field_dict["mime_type"] = mime_type
        if on_duplicate is not UNSET:
            field_dict["on_duplicate"] = on_duplicate
        if path is not UNSET:
            field_dict["path"] = path
        if tags is not UNSET:
            field_dict["tags"] = tags
        if text is not UNSET:
            field_dict["text"] = text
        if title is not UNSET:
            field_dict["title"] = title
        if url is not UNSET:
            field_dict["url"] = url
        if use_sitemap is not UNSET:
            field_dict["use_sitemap"] = use_sitemap

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.document_create_config import DocumentCreateConfig
        from ..models.field_map_in import FieldMapIn

        d = dict(src_dict)
        source_kind = d.pop("source_kind")

        def _parse_asset_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        asset_id = _parse_asset_id(d.pop("asset_id", UNSET))

        _config = d.pop("config", UNSET)
        config: Union[Unset, DocumentCreateConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = DocumentCreateConfig.from_dict(_config)

        def _parse_content_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_base64 = _parse_content_base64(d.pop("content_base64", UNSET))

        content_selector = d.pop("content_selector", UNSET)

        credential_id = d.pop("credential_id", UNSET)

        exclude_selectors = cast(list[str], d.pop("exclude_selectors", UNSET))

        def _parse_field_map(data: object) -> Union["FieldMapIn", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                field_map_type_0 = FieldMapIn.from_dict(data)

                return field_map_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FieldMapIn", None, Unset], data)

        field_map = _parse_field_map(d.pop("field_map", UNSET))

        filename = d.pop("filename", UNSET)

        glob = d.pop("glob", UNSET)

        def _parse_max_pages(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_pages = _parse_max_pages(d.pop("max_pages", UNSET))

        mime_allowlist = cast(list[str], d.pop("mime_allowlist", UNSET))

        mime_type = d.pop("mime_type", UNSET)

        _on_duplicate = d.pop("on_duplicate", UNSET)
        on_duplicate: Union[Unset, DocumentCreateOnDuplicate]
        if isinstance(_on_duplicate, Unset):
            on_duplicate = UNSET
        else:
            on_duplicate = DocumentCreateOnDuplicate(_on_duplicate)

        path = d.pop("path", UNSET)

        tags = cast(list[str], d.pop("tags", UNSET))

        def _parse_text(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        text = _parse_text(d.pop("text", UNSET))

        title = d.pop("title", UNSET)

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        use_sitemap = d.pop("use_sitemap", UNSET)

        document_create = cls(
            source_kind=source_kind,
            asset_id=asset_id,
            config=config,
            content_base64=content_base64,
            content_selector=content_selector,
            credential_id=credential_id,
            exclude_selectors=exclude_selectors,
            field_map=field_map,
            filename=filename,
            glob=glob,
            max_pages=max_pages,
            mime_allowlist=mime_allowlist,
            mime_type=mime_type,
            on_duplicate=on_duplicate,
            path=path,
            tags=tags,
            text=text,
            title=title,
            url=url,
            use_sitemap=use_sitemap,
        )

        document_create.additional_properties = d
        return document_create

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
