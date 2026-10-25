"""Brand-icon validation (§17.2) — what a plugin may ship as its mark."""

import pytest
from tamtree_kernel.svg_icon import MAX_ICON_BYTES, IconRejected, validate_icon

VALID = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    b'<path d="M4 4h16v16H4z" fill="#0A66C2"/></svg>'
)


def test_a_plain_brand_mark_is_accepted_unchanged() -> None:
    asset = validate_icon(VALID)
    # Nothing is rewritten: what the author committed is what a browser gets.
    assert asset.svg == VALID
    assert len(asset.digest) == 16


def test_the_digest_is_content_addressed() -> None:
    other = VALID.replace(b"#0A66C2", b"#FF0000")
    assert validate_icon(VALID).digest != validate_icon(other).digest
    assert validate_icon(VALID).digest == validate_icon(VALID).digest


def test_gradients_and_clip_paths_still_render() -> None:
    """The allowlist has to be wide enough for real logos, not just squares."""
    gradient = (
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs>'
            b'<linearGradient id="g"><stop offset="0" stop-color="#fff"/></linearGradient>'
            b'</defs><circle cx="12" cy="12" r="8" fill="url" clip-path="url"/></svg>'
        )
        .replace(b'fill="url"', b'fill="#123456"')
        .replace(b'clip-path="url"', b'clip-rule="evenodd"')
    )
    assert validate_icon(gradient).svg == gradient


@pytest.mark.parametrize(
    ("svg", "reason"),
    [
        (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><script/></svg>', "script"),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            b'<path d="M1 1" onload="steal()"/></svg>',
            "onload",
        ),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            b"<foreignObject><b>hi</b></foreignObject></svg>",
            "foreignObject",
        ),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            b'<path d="M1 1" style="fill:url(http://evil.example/x)"/></svg>',
            "style",
        ),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            b'<use href="https://evil.example/x.svg#a"/></svg>',
            "external reference",
        ),
    ],
)
def test_active_or_outbound_content_is_refused(svg: bytes, reason: str) -> None:
    """Refused, not stripped — the icon you ship is the icon you tested."""
    with pytest.raises(IconRejected):
        validate_icon(svg)


def test_a_same_document_reference_is_allowed() -> None:
    """`#id` points inside the file, so it needs no network and is fine."""
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        b'<defs><path id="a" d="M1 1"/></defs><use href="#a"/></svg>'
    )
    assert validate_icon(svg).svg == svg


@pytest.mark.parametrize(
    "view_box",
    [b'viewBox="0 0 32 24"', b'viewBox="0 0 24 0"', b'viewBox="0 0 24"'],
)
def test_a_non_square_viewbox_is_refused(view_box: bytes) -> None:
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" ' + view_box + b'><path d="M1 1"/></svg>'
    with pytest.raises(IconRejected, match="viewBox"):
        validate_icon(svg)


def test_a_missing_viewbox_is_refused() -> None:
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M1 1"/></svg>'
    with pytest.raises(IconRejected, match="viewBox"):
        validate_icon(svg)


def test_an_oversized_icon_is_refused_before_it_is_parsed() -> None:
    with pytest.raises(IconRejected, match="ceiling"):
        validate_icon(b"<svg>" + b"x" * MAX_ICON_BYTES)


def test_a_non_svg_root_is_refused() -> None:
    with pytest.raises(IconRejected, match="not <svg>"):
        validate_icon(b'<html xmlns="http://www.w3.org/2000/svg"><body/></html>')


def test_unparseable_bytes_are_refused_rather_than_raised_raw() -> None:
    with pytest.raises(IconRejected, match="parseable"):
        validate_icon(b"<svg viewBox='0 0 1 1'>")


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(IconRejected, match="empty"):
        validate_icon(b"   ")


def test_a_fill_may_reach_a_gradient_in_the_same_file() -> None:
    """`url(#id)` resolves inside the document — how real logos (Instagram's,
    for one) paint gradients and clip paths. Nothing is fetched."""
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs>'
        b'<radialGradient id="g" cx="12" cy="12" r="12" fx="6" fy="18" fr="0">'
        b'<stop offset="0" stop-color="#fd5"/><stop offset="1" stop-color="#ff543e"/>'
        b'</radialGradient><clipPath id="c"><rect width="24" height="24" rx="6"/></clipPath>'
        b'</defs><rect width="24" height="24" fill="url(#g)" clip-path="url( #c )"/></svg>'
    )
    assert validate_icon(svg).svg == svg


@pytest.mark.parametrize(
    "value",
    [
        b"url(http://evil.example/x.svg#g)",
        b"url(//evil.example/x)",
        b"url(data:image/svg+xml;base64,PHN2Zz4=)",
        b"url(other.svg#g)",
        b"url(#g) url(https://evil.example/x)",  # one local reference does not excuse another
    ],
)
def test_any_url_that_leaves_the_file_is_still_refused(value: bytes) -> None:
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        b'<defs><linearGradient id="g"/></defs><rect width="24" height="24" fill="'
        + value
        + b'"/></svg>'
    )
    with pytest.raises(IconRejected, match="url"):
        validate_icon(svg)
