"""Brand-icon SVG validation (§17.2).

A plugin declares `manifest.icon` as a path to an SVG inside its own package;
this module is what decides whether that file is servable. It **refuses**
rather than strips: a drawing with a `<script>` in it is not quietly
neutered and shipped, it fails the plugin's boot, because an author who
bundled something active deserves to hear about it rather than to ship a
silently different picture than the one they tested.

The frontend renders the result through `<img src=…>`, never inlined into the
document, so a mistake here is not the only barrier between a hostile SVG and
script execution — a replaced element cannot run script whatever its content.
That is deliberately belt-and-braces: this allowlist is free to stay strict
enough to audit by reading it, rather than having to be exhaustively correct.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import ParseError, fromstring

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

MAX_ICON_BYTES = 20 * 1024

#: Shape and paint primitives a brand mark actually needs. Anything outside
#: this set is refused rather than dropped — see the module docstring.
ALLOWED_ELEMENTS = frozenset(
    {
        "svg",
        "g",
        "path",
        "circle",
        "rect",
        "ellipse",
        "polygon",
        "polyline",
        "line",
        "defs",
        "linearGradient",
        "radialGradient",
        "stop",
        "clipPath",
        "mask",
        "title",
        "desc",
        "use",
    }
)

#: Presentation and geometry attributes. Deliberately no `style` (a `url()` in
#: it is an egress channel) and no `class` (nothing external styles these).
ALLOWED_ATTRIBUTES = frozenset(
    {
        "id",
        "viewBox",
        "xmlns",
        "width",
        "height",
        "x",
        "y",
        "x1",
        "x2",
        "y1",
        "y2",
        "cx",
        "cy",
        "r",
        # A radial gradient's focal point and radius: geometry, not a reference.
        "fx",
        "fy",
        "fr",
        "rx",
        "ry",
        "d",
        "points",
        "fill",
        "fill-rule",
        "fill-opacity",
        "stroke",
        "stroke-width",
        "stroke-linecap",
        "stroke-linejoin",
        "stroke-miterlimit",
        "stroke-dasharray",
        "stroke-opacity",
        "opacity",
        "transform",
        "gradientUnits",
        "gradientTransform",
        "spreadMethod",
        "offset",
        "stop-color",
        "stop-opacity",
        "clip-path",
        "clip-rule",
        "mask",
        "maskUnits",
        "clipPathUnits",
        "href",
        "version",
        "preserveAspectRatio",
    }
)

_URL_CALL = re.compile(r"url\s*\(", re.IGNORECASE)
#: The one `url(...)` an icon may use: a fragment naming an element of the same
#: document — how a fill reaches a gradient (`fill="url(#g)"`) or a clip its
#: path. It resolves inside the file, so there is nothing to fetch; anything
#: else inside the parentheses (a scheme, a path, a bare file) is refused.
_LOCAL_URL_CALL = re.compile(r"url\s*\(\s*#[A-Za-z_][\w.:-]*\s*\)", re.IGNORECASE)


class IconRejected(ValueError):
    """The bundled SVG is not servable. The message names what and why."""


@dataclass(frozen=True)
class IconAsset:
    """A validated brand icon, ready to serve."""

    svg: bytes
    #: Content hash, for the route's ETag and cache key.
    digest: str


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if tag.startswith("{") else tag


def _attr_name(raw: str) -> str:
    """Attribute name for allowlisting, namespace-qualified ones included.

    `xlink:href` arrives as `{http://www.w3.org/1999/xlink}href` and must be
    judged as `href` — the same rule, since an off-document reference is
    equally a reference whichever namespace spelled it.
    """
    if raw.startswith("{"):
        namespace, local = raw[1:].split("}", 1)
        return local if namespace in (SVG_NS, XLINK_NS) else raw
    return raw


def _check_reference(element_name: str, value: str) -> None:
    """A reference may point inside this document and nowhere else."""
    if not value.startswith("#"):
        raise IconRejected(
            f"<{element_name}> references {value!r} — a brand icon may only "
            "reference its own document (a '#id' fragment). An external "
            "reference would make rendering depend on a network fetch"
        )


def _check_element(element: Element) -> None:
    name = _localname(element.tag)
    if name not in ALLOWED_ELEMENTS:
        raise IconRejected(
            f"<{name}> is not allowed in a brand icon. Allowed elements are the "
            f"shape and paint primitives: {', '.join(sorted(ALLOWED_ELEMENTS))}"
        )

    for raw_attribute, value in element.attrib.items():
        attribute = _attr_name(raw_attribute)
        if attribute.lower().startswith("on"):
            raise IconRejected(
                f"<{name}> carries the event handler {attribute!r} — a brand icon "
                "is a drawing, not a program"
            )
        if attribute == "style":
            raise IconRejected(
                f"<{name}> carries a style attribute — use presentation attributes "
                "(fill, stroke, opacity) instead. A style value can smuggle a url() fetch"
            )
        if attribute not in ALLOWED_ATTRIBUTES:
            raise IconRejected(
                f"<{name}> carries the unsupported attribute {attribute!r} — refused "
                "rather than dropped, so the icon you ship is the icon you tested"
            )
        if attribute == "href":
            _check_reference(name, value)
        if _URL_CALL.search(_LOCAL_URL_CALL.sub("", value)):
            raise IconRejected(
                f"<{name}> has a url(...) in its {attribute!r} — an external fetch at "
                "render time is exactly what bundling the icon exists to avoid"
            )

    for child in element:
        _check_element(child)


def _check_viewbox(root: Element) -> None:
    view_box = root.get("viewBox")
    if view_box is None:
        raise IconRejected(
            "the <svg> declares no viewBox — without one it cannot scale "
            "predictably into the palette's tile"
        )
    parts = view_box.replace(",", " ").split()
    if len(parts) != 4:
        raise IconRejected(f"viewBox {view_box!r} is not four numbers")
    try:
        _, _, width, height = (float(part) for part in parts)
    except ValueError as exc:
        raise IconRejected(f"viewBox {view_box!r} is not four numbers") from exc
    if width <= 0 or height <= 0:
        raise IconRejected(f"viewBox {view_box!r} has a non-positive extent")
    if abs(width - height) > 0.01:
        raise IconRejected(
            f"viewBox {view_box!r} is {width:g}x{height:g}, not square — the palette "
            "renders every icon in a square tile, so a non-square drawing would be "
            "letterboxed differently from every mark beside it"
        )


def validate_icon(data: bytes) -> IconAsset:
    """Validate a bundled brand icon, or raise `IconRejected` naming the problem.

    Returns the bytes unchanged on success — nothing is rewritten, so what a
    plugin author committed is byte-for-byte what a browser is served.
    """
    if len(data) > MAX_ICON_BYTES:
        raise IconRejected(
            f"icon is {len(data)} bytes, over the {MAX_ICON_BYTES}-byte ceiling. "
            "A brand mark is flat vector art; this is usually an embedded raster"
        )
    if not data.strip():
        raise IconRejected("icon file is empty")

    try:
        root = fromstring(data)
    except ParseError as exc:
        raise IconRejected(f"icon is not parseable XML: {exc}") from exc
    except Exception as exc:  # defusedxml refuses entity/DTD attacks by type
        raise IconRejected(f"icon was refused by the XML parser: {exc}") from exc

    if _localname(root.tag) != "svg":
        raise IconRejected(f"icon's root element is <{_localname(root.tag)}>, not <svg>")

    _check_viewbox(root)
    _check_element(root)

    return IconAsset(svg=data, digest=hashlib.sha256(data).hexdigest()[:16])
