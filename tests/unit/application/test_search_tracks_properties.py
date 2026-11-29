"""Property-based tests for track search filtering and query builders."""

from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.application.dtos.review_dtos import SearchTracksCommand
from app.application.use_cases.admin.search_external_tracks import _build_queries
from app.application.use_cases.review.search_tracks import SearchTracksUseCase
from app.domain.models.track import Track


def _make_track(
    *,
    title: str = "Track Title",
    artist: str = "Artist Name",
    album: str | None = "Album Name",
    duration_seconds: int = 180,
) -> Track:
    return Track(
        title=title,
        artist=artist,
        album=album,
        duration_seconds=duration_seconds,
        genre="Rock",
    )


@given(
    title=st.text(min_size=1, max_size=30),
    artist=st.text(min_size=1, max_size=30),
    album=st.one_of(st.none(), st.text(max_size=30)),
    duration=st.integers(min_value=1, max_value=3600),
    min_dur=st.one_of(st.none(), st.integers(min_value=0, max_value=4000)),
    max_dur=st.one_of(st.none(), st.integers(min_value=0, max_value=4000)),
)
@example(
    title="Song",
    artist="Band",
    album="Record",
    duration=180,
    min_dur=200,
    max_dur=100,
)
@settings(max_examples=50, deadline=None)
def test_matches_search_filters_empty_and_duration_invariants(
    title: str,
    artist: str,
    album: str | None,
    duration: int,
    min_dur: int | None,
    max_dur: int | None,
) -> None:
    track = _make_track(
        title=title,
        artist=artist,
        album=album,
        duration_seconds=duration,
    )

    assert SearchTracksUseCase._matches_search_filters(track, "", "") is True

    expected = (min_dur is None or duration >= min_dur) and (
        max_dur is None or duration <= max_dur
    )
    actual = SearchTracksUseCase._matches_search_filters(
        track,
        "",
        "",
        min_duration=min_dur,
        max_duration=max_dur,
    )
    assert actual is expected

    if min_dur is not None and max_dur is not None and min_dur > max_dur:
        assert actual is False


@given(
    title=st.text(min_size=1, max_size=30),
    artist=st.text(min_size=1, max_size=30),
    album=st.one_of(st.none(), st.text(max_size=30)),
    artist_filter=st.text(max_size=10).map(str.lower),
    title_filter=st.text(max_size=10).map(str.lower),
    album_filter=st.text(max_size=10).map(str.lower),
)
@example(
    title="Bohemian Rhapsody",
    artist="Queen",
    album="A Night at the Opera",
    artist_filter="queen",
    title_filter="bohemian",
    album_filter="opera",
)
@settings(max_examples=50, deadline=None)
def test_matches_search_filters_conjunctive_monotonicity(
    title: str,
    artist: str,
    album: str | None,
    artist_filter: str,
    title_filter: str,
    album_filter: str,
) -> None:
    track = _make_track(title=title, artist=artist, album=album)

    full_match = SearchTracksUseCase._matches_search_filters(
        track,
        artist_filter,
        title_filter,
        album_filter=album_filter,
    )
    no_album = SearchTracksUseCase._matches_search_filters(
        track,
        artist_filter,
        title_filter,
        album_filter="",
    )
    no_title = SearchTracksUseCase._matches_search_filters(
        track,
        artist_filter,
        "",
        album_filter=album_filter,
    )
    no_artist = SearchTracksUseCase._matches_search_filters(
        track,
        "",
        title_filter,
        album_filter=album_filter,
    )

    if full_match:
        assert no_album is True
        assert no_title is True
        assert no_artist is True


@given(
    artist=st.one_of(st.none(), st.text(max_size=25)),
    query=st.one_of(st.none(), st.text(max_size=25)),
    album=st.one_of(st.none(), st.text(max_size=25)),
    genre=st.one_of(st.none(), st.text(max_size=25)),
    year=st.one_of(st.none(), st.integers(min_value=1900, max_value=2030)),
)
@example(artist="Queen", query="Killer Queen", album=None, genre=None, year=None)
@example(artist=None, query=None, album=None, genre=None, year=1975)
@example(artist=None, query=None, album=None, genre=None, year=None)
@settings(max_examples=50, deadline=None)
def test_build_fallback_query_formatting_invariants(
    artist: str | None,
    query: str | None,
    album: str | None,
    genre: str | None,
    year: int | None,
) -> None:
    cmd = SearchTracksCommand(
        user_id=1,
        artist=artist,
        query=query,
        album=album,
        genre=genre,
        year=year,
    )
    result = SearchTracksUseCase._build_fallback_query(cmd)
    clean_artist = (artist or "").strip()
    clean_query = (query or "").strip()

    if clean_artist and clean_query:
        assert result == f"artist:{clean_artist} {clean_query}"
    elif clean_artist:
        assert result == f"artist:{clean_artist}"
    elif query or album or genre or year is not None:
        assert isinstance(result, str) and result != ""
    else:
        assert result is None


@given(
    title=st.one_of(st.none(), st.text(max_size=30)),
    artist=st.one_of(st.none(), st.text(max_size=30)),
)
@example(title="Time", artist="Pink Floyd")
@example(title="Time", artist=None)
@example(title=None, artist="Pink Floyd")
@settings(max_examples=50, deadline=None)
def test_search_external_tracks_build_queries_invariants(
    title: str | None,
    artist: str | None,
) -> None:
    spotify_query, fallback_query = _build_queries(title, artist)
    clean_title = (title or "").strip()
    clean_artist = (artist or "").strip()

    assert isinstance(spotify_query, str)
    assert isinstance(fallback_query, str)

    if clean_title and clean_artist:
        assert spotify_query == f"track:{clean_title} artist:{clean_artist}"
        assert fallback_query == f"{clean_artist} {clean_title}"
    elif clean_title:
        assert spotify_query == clean_title
        assert fallback_query == clean_title
    else:
        assert spotify_query == f"artist:{clean_artist}"
        assert fallback_query == clean_artist
