"""Property-based tests for genre alias expansion and token-safe matching."""

import unicodedata

from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.domain.services.genre_names import (
    GENRE_DB_TO_CANONICAL,
    expand_genre_aliases,
    expand_genre_db_values,
    genre_matches_preference,
)

_KNOWN_GENRE_PAIRS = tuple(GENRE_DB_TO_CANONICAL.items())


def _strip_diacritics(value: str) -> str:
    return "".join(
        ch
        for ch in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(ch)
    )


@given(text=st.text())
@example(text="")
@example(text="   \t\n ")
@example(text="---!!!///...")
@example(text="Rock & Roll / Indie-Pop")
@settings(max_examples=50, deadline=None)
def test_expand_genre_helpers_never_raise_on_arbitrary_text(text: str) -> None:
    aliases = expand_genre_aliases(text)
    db_values = expand_genre_db_values(text)
    assert isinstance(aliases, tuple)
    assert isinstance(db_values, tuple)


@given(
    whitespace=st.text(alphabet=" \t\r\n"),
    punct_or_ws=st.text(alphabet=" \t\r\n!@#$%^&*()-_=+[]{}|;:'\",.<>?/\\~`"),
)
@example(whitespace="", punct_or_ws="---!!!")
@example(whitespace="   ", punct_or_ws="   ")
@settings(max_examples=50, deadline=None)
def test_expand_genre_blank_and_punctuation_invariants(
    whitespace: str,
    punct_or_ws: str,
) -> None:
    assert expand_genre_aliases(punct_or_ws) == ()
    assert expand_genre_aliases(whitespace) == ()
    assert expand_genre_db_values(whitespace) == ()


@given(
    pair=st.sampled_from(_KNOWN_GENRE_PAIRS),
    case_mode=st.sampled_from(["lower", "upper", "title"]),
    strip_accents=st.booleans(),
    leading_punct=st.text(alphabet=" !/-", max_size=2),
    trailing_punct=st.text(alphabet=" !/-", max_size=2),
)
@example(
    pair=("eletrônica", "Electronic"),
    case_mode="upper",
    strip_accents=True,
    leading_punct=" ",
    trailing_punct="!",
)
@settings(max_examples=50, deadline=None)
def test_genre_matches_preference_case_diacritic_punctuation_invariance(
    pair: tuple[str, str],
    case_mode: str,
    strip_accents: bool,
    leading_punct: str,
    trailing_punct: str,
) -> None:
    alias, canonical = pair
    variant = _strip_diacritics(alias) if strip_accents else alias
    if case_mode == "lower":
        variant = variant.lower()
    elif case_mode == "upper":
        variant = variant.upper()
    else:
        variant = variant.title()
    decorated = f"{leading_punct}{variant}{trailing_punct}"

    assert genre_matches_preference(decorated, canonical) is True
    assert genre_matches_preference(decorated, alias) is True
    assert genre_matches_preference(alias, decorated) is True


@given(
    prefix=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789", min_size=2, max_size=6
    ),
    suffix=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789", min_size=2, max_size=6
    ),
)
@example(prefix="k", suffix="xyz")
@example(prefix="non", suffix="ular")
@settings(max_examples=50, deadline=None)
def test_genre_matches_preference_token_boundary_safety(
    prefix: str,
    suffix: str,
) -> None:
    compound = f"{prefix}pop{suffix}"
    if compound not in expand_genre_db_values("pop"):
        assert genre_matches_preference(compound, "pop") is False
    assert genre_matches_preference("   ", "pop") is False
