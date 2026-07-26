from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.http_operation_spec_method import HttpOperationSpecMethod
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.http_auth_spec import HttpAuthSpec
    from ..models.http_operation_spec_body_type_0 import HttpOperationSpecBodyType0
    from ..models.http_operation_spec_headers import HttpOperationSpecHeaders
    from ..models.http_operation_spec_query import HttpOperationSpecQuery
    from ..models.http_pagination_spec import HttpPaginationSpec
    from ..models.http_response_spec import HttpResponseSpec


T = TypeVar("T", bound="HttpOperationSpec")


@_attrs_define
class HttpOperationSpec:
    """Declarative connector operation (WS2/OC3, §17.3) — the implementation half
    of a declarative extension, interpreted by a generic core runtime.

    One spec, one runtime, consumed by declarative knowledge sources (G5) and
    declarative nodes (H6): the shape is deliberately family-agnostic, because a
    second near-identical executor per family is exactly the duplication the
    two-tier model exists to prevent.

    Every string field supports `{param.x}` / `{credential.y}` templating
    (`templating.py`), validated here at parse time so a malformed or unsafe spec
    is refused before anything executes.

    **Which namespaces are in scope is the embedding spec's call, not this one's.**
    An operation is family-agnostic, and `{item.x}` is meaningful only where there
    *is* an input item (a declarative node, §6.6 `per_item`). So this validator
    checks the templates are well *formed* against every known namespace, and each
    embedding spec re-walks the same strings with the namespaces it actually
    admits — `DeclarativeNodeSpec` allows `item` in its operation, and
    `KnowledgeSourceSpec` and `LoadOptionsSpec` refuse it. Both checks are parse
    time, so no spec that references an item it will never have can reach storage.

        Attributes:
            url (str):
            auth (Union['HttpAuthSpec', None, Unset]):
            body (Union['HttpOperationSpecBodyType0', None, Unset]):
            headers (Union[Unset, HttpOperationSpecHeaders]):
            method (Union[Unset, HttpOperationSpecMethod]):  Default: HttpOperationSpecMethod.GET.
            pagination (Union[Unset, HttpPaginationSpec]): How to walk past the first page (§17.3).

                `max_pages` is capped at `MAX_PAGES_CAP` by the schema rather than clamped at
                runtime: a spec asking for more is refused where the author can see it, not
                silently truncated on a server they cannot inspect.
            per_item (Union[Unset, bool]):  Default: False.
            query (Union[Unset, HttpOperationSpecQuery]):
            response (Union[Unset, HttpResponseSpec]): How to read the body, and where the records live inside it (§17.3).
    """

    url: str
    auth: Union["HttpAuthSpec", None, Unset] = UNSET
    body: Union["HttpOperationSpecBodyType0", None, Unset] = UNSET
    headers: Union[Unset, "HttpOperationSpecHeaders"] = UNSET
    method: Union[Unset, HttpOperationSpecMethod] = HttpOperationSpecMethod.GET
    pagination: Union[Unset, "HttpPaginationSpec"] = UNSET
    per_item: Union[Unset, bool] = False
    query: Union[Unset, "HttpOperationSpecQuery"] = UNSET
    response: Union[Unset, "HttpResponseSpec"] = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.http_auth_spec import HttpAuthSpec
        from ..models.http_operation_spec_body_type_0 import HttpOperationSpecBodyType0

        url = self.url

        auth: Union[None, Unset, dict[str, Any]]
        if isinstance(self.auth, Unset):
            auth = UNSET
        elif isinstance(self.auth, HttpAuthSpec):
            auth = self.auth.to_dict()
        else:
            auth = self.auth

        body: Union[None, Unset, dict[str, Any]]
        if isinstance(self.body, Unset):
            body = UNSET
        elif isinstance(self.body, HttpOperationSpecBodyType0):
            body = self.body.to_dict()
        else:
            body = self.body

        headers: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.headers, Unset):
            headers = self.headers.to_dict()

        method: Union[Unset, str] = UNSET
        if not isinstance(self.method, Unset):
            method = self.method.value

        pagination: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.pagination, Unset):
            pagination = self.pagination.to_dict()

        per_item = self.per_item

        query: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.query, Unset):
            query = self.query.to_dict()

        response: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.response, Unset):
            response = self.response.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "url": url,
            }
        )
        if auth is not UNSET:
            field_dict["auth"] = auth
        if body is not UNSET:
            field_dict["body"] = body
        if headers is not UNSET:
            field_dict["headers"] = headers
        if method is not UNSET:
            field_dict["method"] = method
        if pagination is not UNSET:
            field_dict["pagination"] = pagination
        if per_item is not UNSET:
            field_dict["per_item"] = per_item
        if query is not UNSET:
            field_dict["query"] = query
        if response is not UNSET:
            field_dict["response"] = response

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.http_auth_spec import HttpAuthSpec
        from ..models.http_operation_spec_body_type_0 import HttpOperationSpecBodyType0
        from ..models.http_operation_spec_headers import HttpOperationSpecHeaders
        from ..models.http_operation_spec_query import HttpOperationSpecQuery
        from ..models.http_pagination_spec import HttpPaginationSpec
        from ..models.http_response_spec import HttpResponseSpec

        d = dict(src_dict)
        url = d.pop("url")

        def _parse_auth(data: object) -> Union["HttpAuthSpec", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                auth_type_0 = HttpAuthSpec.from_dict(data)

                return auth_type_0
            except:  # noqa: E722
                pass
            return cast(Union["HttpAuthSpec", None, Unset], data)

        auth = _parse_auth(d.pop("auth", UNSET))

        def _parse_body(data: object) -> Union["HttpOperationSpecBodyType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                body_type_0 = HttpOperationSpecBodyType0.from_dict(data)

                return body_type_0
            except:  # noqa: E722
                pass
            return cast(Union["HttpOperationSpecBodyType0", None, Unset], data)

        body = _parse_body(d.pop("body", UNSET))

        _headers = d.pop("headers", UNSET)
        headers: Union[Unset, HttpOperationSpecHeaders]
        if isinstance(_headers, Unset):
            headers = UNSET
        else:
            headers = HttpOperationSpecHeaders.from_dict(_headers)

        _method = d.pop("method", UNSET)
        method: Union[Unset, HttpOperationSpecMethod]
        if isinstance(_method, Unset):
            method = UNSET
        else:
            method = HttpOperationSpecMethod(_method)

        _pagination = d.pop("pagination", UNSET)
        pagination: Union[Unset, HttpPaginationSpec]
        if isinstance(_pagination, Unset):
            pagination = UNSET
        else:
            pagination = HttpPaginationSpec.from_dict(_pagination)

        per_item = d.pop("per_item", UNSET)

        _query = d.pop("query", UNSET)
        query: Union[Unset, HttpOperationSpecQuery]
        if isinstance(_query, Unset):
            query = UNSET
        else:
            query = HttpOperationSpecQuery.from_dict(_query)

        _response = d.pop("response", UNSET)
        response: Union[Unset, HttpResponseSpec]
        if isinstance(_response, Unset):
            response = UNSET
        else:
            response = HttpResponseSpec.from_dict(_response)

        http_operation_spec = cls(
            url=url,
            auth=auth,
            body=body,
            headers=headers,
            method=method,
            pagination=pagination,
            per_item=per_item,
            query=query,
            response=response,
        )

        return http_operation_spec
