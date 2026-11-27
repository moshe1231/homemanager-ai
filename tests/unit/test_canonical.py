"""CAN-01..03: canonical serialization and hashing (ADR-0005)."""

from __future__ import annotations

import hashlib
import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hermes_homemanager.domain.canonical import (
    MAX_SAFE_INTEGER,
    CanonicalizationError,
    canonical_bytes,
    canonical_json,
    sha256_hex,
    short_hash,
)

pytestmark = pytest.mark.security

# Fixed vectors: these bytes are part of the contract. Changing them changes every plan hash.
VECTORS = [
    ({}, "{}"),
    ([], "[]"),
    (None, "null"),
    (True, "true"),
    (0, "0"),
    (-7, "-7"),
    ("", '""'),
    ({"b": 1, "a": [1, 2, {"d": None, "c": False}]}, '{"a":[1,2,{"c":false,"d":null}],"b":1}'),
    ({"é": "ç", "e": '\n\t"\\'}, '{"e":"\\n\\t\\"\\\\","é":"ç"}'),
    ({"\u20ac": 1, "\U0001f600": 2, "\uffff": 3}, '{"€":1,"\U0001f600":2,"\uffff":3}'),
    ([MAX_SAFE_INTEGER, -MAX_SAFE_INTEGER], f"[{MAX_SAFE_INTEGER},-{MAX_SAFE_INTEGER}]"),
]


@pytest.mark.parametrize(("value", "expected"), VECTORS)
def test_can01_fixed_vectors(value: object, expected: str) -> None:
    assert canonical_json(value) == expected
    assert sha256_hex(value) == hashlib.sha256(expected.encode()).hexdigest()


def test_can01_keys_sorted_by_utf16_code_units_not_code_points() -> None:
    # By code point U+FFFF < U+1F600; in UTF-16 U+1F600 is D83D DE00 < FFFF. JCS uses UTF-16.
    text = canonical_json({"\uffff": 2, "\U0001f600": 1})
    assert text.index("\U0001f600") < text.index("\uffff")
    assert sorted(["\uffff", "\U0001f600"]) == ["\uffff", "\U0001f600"]  # code-point order is the other way


@pytest.mark.parametrize(
    "bad",
    [
        1.5,
        {"a": 0.0},
        [float("nan")],
        MAX_SAFE_INTEGER + 1,
        -(MAX_SAFE_INTEGER + 1),
        {1: "x"},
        b"bytes",
        {"a": {1, 2}},
        "\ud800",
        {"\udfff": 1},
        object(),
    ],
)
def test_can03_rejects_values_outside_the_subset(bad: object) -> None:
    with pytest.raises(CanonicalizationError):
        canonical_bytes(bad)


def test_can03_rejects_excessive_nesting() -> None:
    v: object = 1
    for _ in range(70):
        v = [v]
    with pytest.raises(CanonicalizationError):
        canonical_bytes(v)


def test_tuple_and_list_are_equivalent() -> None:
    assert canonical_json((1, 2)) == canonical_json([1, 2])


def test_short_hash_bounds() -> None:
    h = sha256_hex({"x": 1})
    assert short_hash(h) == h[:8]
    with pytest.raises(ValueError, match="short hash"):
        short_hash(h, 7)
    with pytest.raises(ValueError, match="short hash"):
        short_hash(h, 65)


json_values = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(min_value=-MAX_SAFE_INTEGER, max_value=MAX_SAFE_INTEGER)
    | st.text(st.characters(exclude_categories=("Cs",))),
    lambda children: (
        st.lists(children, max_size=5)
        | st.dictionaries(st.text(st.characters(exclude_categories=("Cs",)), max_size=8), children, max_size=5)
    ),
    max_leaves=25,
)


@settings(max_examples=300, deadline=None)
@given(json_values)
def test_can01_roundtrip_and_stability(value: object) -> None:
    text = canonical_json(value)
    # The output is valid JSON that parses back to the same value ...
    assert json.loads(text) == value
    # ... and re-canonicalizing the parsed value is a fixed point.
    assert canonical_json(json.loads(text)) == text


@settings(max_examples=300, deadline=None)
@given(
    st.dictionaries(
        st.text(max_size=6, alphabet=st.characters(exclude_categories=("Cs",))),
        st.integers(0, 9),
        min_size=1,
        max_size=8,
    ),
    st.randoms(),
)
def test_can01_key_insertion_order_is_irrelevant(d: dict[str, int], rnd: object) -> None:
    items = list(d.items())
    rnd.shuffle(items)  # type: ignore[attr-defined]
    assert canonical_json(dict(items)) == canonical_json(d)


def _typed(v: object) -> object:
    """Type-tagged view so that True and 1 (equal in Python) are distinguished."""
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, int):
        return ("int", v)
    if isinstance(v, (list, tuple)):
        return ("list", [_typed(x) for x in v])
    if isinstance(v, dict):
        return ("dict", sorted((k, _typed(x)) for k, x in v.items()))
    return (type(v).__name__, v)


@settings(max_examples=500, deadline=None)
@given(json_values, json_values)
def test_can02_equal_canonical_bytes_imply_equal_values(a: object, b: object) -> None:
    if canonical_json(a) == canonical_json(b):
        assert _typed(a) == _typed(b)
    else:
        assert _typed(a) != _typed(b)


def test_can02_bool_and_int_do_not_collide() -> None:
    assert canonical_json(True) != canonical_json(1)
    assert canonical_json({"a": False}) != canonical_json({"a": 0})
