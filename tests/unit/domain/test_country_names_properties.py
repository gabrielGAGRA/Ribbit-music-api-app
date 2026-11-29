"""Property-based tests for country name translation and matching using Hypothesis."""

import unicodedata

from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.domain.services.country_names import (
    COUNTRY_CODE_TO_PT,
    country_matches,
    expand_country_terms,
    translate_country_to_pt,
)

_ALIAS_ITEMS = tuple(COUNTRY_CODE_TO_PT.items())
_PT_TO_ALL_ALIASES: dict[str, list[str]] = {}
for _alias, _canonical in _ALIAS_ITEMS:
    _PT_TO_ALL_ALIASES.setdefault(_canonical, []).append(_alias)


def _strip_diacritics(value: str) -> str:
    return "".join(
        ch
        for ch in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(ch)
    )


@given(value=st.one_of(st.none(), st.text()))
@example(value=None)
@example(value="")
@example(value="   \t\n  ")
@example(value="br")
@example(value="United States")
@settings(max_examples=50, deadline=None)
def test_translate_country_to_pt_idempotence_and_blank_invariance(
    value: str | None,
) -> None:
    first = translate_country_to_pt(value)
    if value is None or not value.strip():
        assert first is None
    else:
        assert first is not None
        assert first == first.strip()
    assert translate_country_to_pt(first) == first


@given(
    item=st.sampled_from(_ALIAS_ITEMS),
    leading_ws=st.text(alphabet=" \t\n", max_size=3),
    trailing_ws=st.text(alphabet=" \t\n", max_size=3),
    case_mode=st.sampled_from(["lower", "upper", "title", "raw"]),
    strip_accents=st.booleans(),
)
@example(
    item=("brasil", "Brasil"),
    leading_ws="  ",
    trailing_ws="\t",
    case_mode="upper",
    strip_accents=True,
)
@settings(max_examples=50, deadline=None)
def test_translate_country_to_pt_alias_invariance(
    item: tuple[str, str],
    leading_ws: str,
    trailing_ws: str,
    case_mode: str,
    strip_accents: bool,
) -> None:
    alias, canonical = item
    variant = _strip_diacritics(alias) if strip_accents else alias
    if case_mode == "lower":
        variant = variant.lower()
    elif case_mode == "upper":
        variant = variant.upper()
    elif case_mode == "title":
        variant = variant.title()
    padded = f"{leading_ws}{variant}{trailing_ws}"
    assert translate_country_to_pt(padded) == canonical


@given(values=st.lists(st.text()))
@example(values=[])
@example(values=["  ", "\t"])
@example(values=["br", "BR", "Brasil", "Brazil", "us", "USA", "UnknownLand"])
@settings(max_examples=50, deadline=None)
def test_expand_country_terms_invariants(values: list[str]) -> None:
    exact_codes, name_terms = expand_country_terms(values)

    assert len(exact_codes) == len(set(exact_codes))
    for code in exact_codes:
        assert code == code.casefold()
        assert len(code) <= 3

    folded_names = [term.casefold() for term in name_terms]
    assert len(folded_names) == len(set(folded_names))
    for name in folded_names:
        assert len(name) > 3


@given(
    track_country=st.one_of(st.none(), st.text()),
    blank_track=st.text(alphabet=" \t\n"),
    expected_nonempty=st.lists(st.text(min_size=1), min_size=1, max_size=5),
)
@example(track_country=None, blank_track="   ", expected_nonempty=["BR"])
@settings(max_examples=50, deadline=None)
def test_country_matches_empty_and_blank_boundaries(
    track_country: str | None,
    blank_track: str,
    expected_nonempty: list[str],
) -> None:
    assert country_matches(track_country, []) is True
    assert country_matches(None, expected_nonempty) is False
    assert country_matches(blank_track, expected_nonempty) is False


@given(
    canonical=st.sampled_from(tuple(_PT_TO_ALL_ALIASES.keys())),
    data=st.data(),
    case_mode=st.sampled_from(["lower", "upper", "title"]),
)
@example(canonical="Brasil", data=None, case_mode="upper")  # type: ignore[arg-type]
@settings(max_examples=50, deadline=None)
def test_country_matches_alias_reflexivity_and_case_insensitivity(
    canonical: str,
    data: st.DataObject | None,
    case_mode: str,
) -> None:
    aliases = _PT_TO_ALL_ALIASES[canonical]
    if data is None:
        alias_a, alias_b = aliases[0], aliases[-1]
    else:
        alias_a = data.draw(st.sampled_from(aliases))
        alias_b = data.draw(st.sampled_from(aliases))

    if case_mode == "lower":
        alias_b = alias_b.lower()
    elif case_mode == "upper":
        alias_b = alias_b.upper()
    else:
        alias_b = alias_b.title()

    assert country_matches(alias_a, [alias_b]) is True
