"""Unit tests for SearchTracksUseCase pagination, filtering, and age gates."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos import SearchTracksCommand
from app.application.ports.repositories.track_repository import TrackRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.ports.services.music_service import (
    CatalogTrack,
    TrackCatalogPort,
    TrackPreview,
    TrackPreviewPort,
)
from app.application.use_cases.review.search_tracks import SearchTracksUseCase
from app.domain.exceptions import EntityNotFoundError
from app.domain.models import Track, User


@pytest.fixture
def mock_user() -> User:
    user = MagicMock(spec=User)
    user.is_adult = True
    user.is_track_restricted_for_minor.return_value = False
    return user


def test_search_tracks_passes_pagination_to_repository(mock_user: User) -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = mock_user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = [
        Track(
            track_id=1,
            title="Bohemian Rhapsody",
            artist="Queen",
            duration_seconds=354,
            genre="Rock",
        )
    ]

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)

    command = SearchTracksCommand(
        user_id=1,
        query="Queen",
        limit=25,
        offset=10,
    )

    result = use_case.execute(command)

    assert len(result) == 1
    assert result[0].title == "Bohemian Rhapsody"
    track_repo.find_by_filters.assert_called_once_with(
        artist=None,
        album=None,
        genre=None,
        country=None,
        year=None,
        min_duration_seconds=None,
        max_duration_seconds=None,
        query="Queen",
        min_rating=None,
        sort_by=None,
        include_deleted=False,
        block_explicit=user_repo.find_by_id.return_value.is_minor.return_value,
        excluded_genre_terms=user_repo.find_by_id.return_value.restricted_genre_terms.return_value,
        limit=25,
        offset=10,
    )


def test_search_tracks_filters_explicit_tracks_for_underage_user() -> None:
    minor_user = User(
        user_id=2,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Minor",
        age=16,
        plan_id=1,
    )
    clean_track = Track(
        track_id=1,
        title="Clean Song",
        artist="Artist",
        duration_seconds=200,
        genre="Pop",
        explicit=False,
    )
    explicit_track = Track(
        track_id=2,
        title="Explicit Song",
        artist="Artist",
        duration_seconds=200,
        genre="Pop",
        explicit=True,
    )
    restricted_genre_track = Track(
        track_id=3,
        title="Clean Rap Song",
        artist="Artist",
        duration_seconds=200,
        genre="Rap",
        explicit=False,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = minor_user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = [
        clean_track,
        explicit_track,
        restricted_genre_track,
    ]

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)
    command = SearchTracksCommand(
        user_id=2,
        artist="Artist",
        album="Album",
        genre="Pop",
        year=2024,
    )

    result = use_case.execute(command)

    assert result == [clean_track]


def test_search_tracks_does_not_use_unclassified_spotify_fallback_for_minors() -> None:
    minor_user = User(
        user_id=3,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Minor",
        age=15,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = minor_user
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = []
    music_service = MagicMock(spec=TrackCatalogPort)

    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
    )

    assert use_case.execute(SearchTracksCommand(user_id=3, query="some song")) == []
    music_service.search_tracks.assert_not_called()


def test_search_tracks_user_not_found_raises_entity_not_found() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = None
    track_repo = MagicMock(spec=TrackRepositoryPort)

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)
    command = SearchTracksCommand(user_id=999, query="anything")

    with pytest.raises(EntityNotFoundError, match="User with ID 999 not found"):
        use_case.execute(command)

    track_repo.find_by_filters.assert_not_called()


def test_search_tracks_spotify_fallback_when_db_empty(mock_user: User) -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = mock_user

    empty_db_tracks: list[Track] = []
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = empty_db_tracks

    def _save_catalog_track(t: Track) -> Track:
        return Track(
            track_id=99,
            title=t.title,
            artist=t.artist,
            duration_seconds=t.duration_seconds,
            genre=t.genre,
            spotify_id=t.spotify_id,
            itunes_preview_url=t.itunes_preview_url,
        )

    track_repo.save.side_effect = _save_catalog_track

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = [
        CatalogTrack(
            external_id="spotify123",
            title="External Track",
            artist="External Artist",
            album="External Album",
            preview_url="https://preview.url",
        )
    ]

    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
    )
    command = SearchTracksCommand(user_id=1, query="External Track")

    results = use_case.execute(command)

    assert len(results) == 1
    assert results[0].track_id == 99
    assert results[0].spotify_id == "spotify123"
    assert results[0].title == "External Track"
    music_service.search_tracks.assert_called_once_with("External Track", limit=50)
    track_repo.save.assert_called_once()


def test_search_tracks_spotify_fallback_enriches_itunes_and_writes_full_delta(
    mock_user: User,
) -> None:
    from app.application.ports.services.catalog_source import TrackCatalogFilePort
    from app.application.ports.services.music_service import (
        TrackPreview,
        TrackPreviewPort,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = mock_user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = []
    track_repo.save.side_effect = lambda t: Track(
        track_id=101,
        title=t.title,
        artist=t.artist,
        album=t.album,
        duration_seconds=t.duration_seconds,
        genre=t.genre,
        country=t.country,
        release_year=t.release_year,
        cover_url=t.cover_url,
        spotify_id=t.spotify_id,
        itunes_preview_url=t.itunes_preview_url,
        explicit=t.explicit,
    )

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = [
        CatalogTrack(
            external_id="sp-new-1",
            title="Fresh Song",
            artist="Fresh Artist",
            album="Fresh Album",
            preview_url=None,
            duration_ms=215_000,
            cover_url=None,
            release_year=2024,
            explicit=True,
        )
    ]

    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.return_value = TrackPreview(
        external_id="it-1",
        title="Fresh Song",
        artist="Fresh Artist",
        preview_url="https://itunes.example.com/fresh.m4a",
        cover_url="https://itunes.example.com/fresh.jpg",
        genre="Indie",
        country="USA",
    )

    catalog_file_port = MagicMock(spec=TrackCatalogFilePort)

    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
        catalog_file_port=catalog_file_port,
    )
    results = use_case.execute(SearchTracksCommand(user_id=1, query="Fresh Song"))

    assert len(results) == 1
    saved = results[0]
    assert saved.duration_seconds == 215
    assert saved.genre == "Indie"
    assert saved.country == "USA"
    assert saved.explicit is True
    assert saved.cover_url == "https://itunes.example.com/fresh.jpg"
    assert saved.itunes_preview_url == "https://itunes.example.com/fresh.m4a"
    assert saved.release_year == 2024

    catalog_file_port.write_track_delta.assert_called_once()
    delta_kwargs = catalog_file_port.write_track_delta.call_args.kwargs
    assert delta_kwargs["title"] == "Fresh Song"
    assert delta_kwargs["artist"] == "Fresh Artist"
    assert delta_kwargs["album"] == "Fresh Album"
    assert delta_kwargs["duration_seconds"] == 215
    assert delta_kwargs["genre"] == "Indie"
    assert delta_kwargs["country"] == "USA"
    assert delta_kwargs["explicit"] is True
    assert delta_kwargs["release_year"] == 2024
    assert delta_kwargs["cover_url"] == "https://itunes.example.com/fresh.jpg"
    assert delta_kwargs["preview_url"] == "https://itunes.example.com/fresh.m4a"
    assert delta_kwargs["spotify_id"] == "sp-new-1"


def test_search_tracks_expands_start_year_and_end_year_range() -> None:
    user = User(
        user_id=1,
        email="adult@ribbit.com",
        password_hash="hash",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = []

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)
    use_case.execute(
        SearchTracksCommand(
            user_id=1,
            artist="Queen",
            start_year=2018,
            end_year=2020,
        )
    )

    track_repo.find_by_filters.assert_called_once_with(
        artist="Queen",
        album=None,
        genre=None,
        country=None,
        year=[2018, 2019, 2020],
        min_duration_seconds=None,
        max_duration_seconds=None,
        query=None,
        min_rating=None,
        sort_by=None,
        include_deleted=False,
        block_explicit=False,
        excluded_genre_terms=(),
        limit=50,
        offset=0,
    )


def test_search_tracks_ignores_mismatched_itunes_preview_metadata() -> None:
    user = User(
        user_id=1,
        email="adult@ribbit.com",
        password_hash="hash",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = []
    track_repo.save.side_effect = lambda t: t

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = [
        CatalogTrack(
            external_id="sp-pirocada-1",
            title="Pirocada Quente",
            artist="MC Teste",
            album="Baile",
            preview_url=None,
            duration_ms=150_000,
            cover_url="https://sp.example.com/cover.jpg",
            release_year=2025,
            explicit=True,
        )
    ]

    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.return_value = TrackPreview(
        external_id="it-other-99",
        title="Completely Different Song",
        artist="Unrelated US Artist",
        preview_url="https://itunes.example.com/wrong.m4a",
        cover_url="https://itunes.example.com/wrong.jpg",
        genre="Country",
        country=None,
    )

    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )
    results = use_case.execute(SearchTracksCommand(user_id=1, query="Pirocada Quente"))

    assert len(results) == 1
    assert results[0].genre == "Unknown"
    assert results[0].itunes_preview_url is None
    assert results[0].cover_url == "https://sp.example.com/cover.jpg"
    assert results[0].country is None


def test_search_tracks_preview_fallback_strips_suffix_and_extra_artists() -> None:
    user = User(
        user_id=1,
        email="adult@ribbit.com",
        password_hash="hash",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = []
    track_repo.save.side_effect = lambda t: t

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = [
        CatalogTrack(
            external_id="sp-pirocada-2",
            title="Pirocada Quente -- Deluxe Remix",
            artist="MC Jvila, Mc Negao Original",
            album="Baile",
            preview_url=None,
            duration_ms=150_000,
            cover_url="https://sp.example.com/cover2.jpg",
            release_year=2025,
            explicit=True,
        )
    ]

    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.side_effect = [
        None,
        TrackPreview(
            external_id="it-ok-1",
            title="Pirocada Quente",
            artist="MC Jvila",
            preview_url="https://itunes.example.com/ok.m4a",
            cover_url="https://itunes.example.com/ok.jpg",
            genre="Baile Funk",
            country=None,
        ),
    ]

    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )
    results = use_case.execute(SearchTracksCommand(user_id=1, query="Pirocada Quente"))

    assert len(results) == 1
    assert results[0].genre == "Baile Funk"
    assert results[0].itunes_preview_url == "https://itunes.example.com/ok.m4a"
    assert [c.args[0] for c in preview_port.find_preview.call_args_list] == [
        "MC Jvila, Mc Negao Original Pirocada Quente -- Deluxe Remix",
        "MC Jvila Pirocada Quente",
    ]


def test_search_tracks_skips_spotify_fallback_and_resort_when_rating_controls_used() -> (
    None
):
    user = User(
        user_id=1,
        email="adult@ribbit.com",
        password_hash="hash",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    t1 = Track(
        track_id=1,
        title="Queen Remix",
        artist="Artist",
        duration_seconds=200,
        genre="Rock",
        average_rating=5.0,
        review_count=2,
    )
    t2 = Track(
        track_id=2,
        title="Queen",
        artist="Artist",
        duration_seconds=200,
        genre="Rock",
        average_rating=3.0,
        review_count=1,
    )
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = [t1, t2]

    music_service = MagicMock()
    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
    )

    res = use_case.execute(
        SearchTracksCommand(
            user_id=1,
            query="Queen",
            min_rating=3.0,
            sort_by="rating_desc",
        )
    )

    assert [t.track_id for t in res] == [1, 2]
    track_repo.find_by_filters.assert_called_once_with(
        artist=None,
        album=None,
        genre=None,
        country=None,
        year=None,
        min_duration_seconds=None,
        max_duration_seconds=None,
        query="Queen",
        min_rating=3.0,
        sort_by="rating_desc",
        include_deleted=False,
        block_explicit=False,
        excluded_genre_terms=(),
        limit=50,
        offset=0,
    )
    music_service.search_tracks.assert_not_called()


def test_search_tracks_includes_deleted_tracks_when_requested_without_fallback() -> (
    None
):
    user = User(
        user_id=1,
        email="admin@ribbit.com",
        password_hash="hash",
        display_name="Admin",
        age=25,
        plan_id=1,
        is_admin=True,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    removed_track = Track(
        track_id=88,
        title="Removed Song",
        artist="Ghost Artist",
        duration_seconds=200,
        genre="Rock",
        is_deleted=True,
    )
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = [removed_track]

    music_service = MagicMock()
    use_case = SearchTracksUseCase(
        user_repo=user_repo,
        track_repo=track_repo,
        music_service=music_service,
    )

    res = use_case.execute(
        SearchTracksCommand(
            user_id=1,
            query="Removed Song",
            include_deleted=True,
        )
    )

    assert res == [removed_track]
    track_repo.find_by_filters.assert_called_once_with(
        artist=None,
        album=None,
        genre=None,
        country=None,
        year=None,
        min_duration_seconds=None,
        max_duration_seconds=None,
        query="Removed Song",
        min_rating=None,
        sort_by=None,
        include_deleted=True,
        block_explicit=False,
        excluded_genre_terms=(),
        limit=50,
        offset=0,
    )
    music_service.search_tracks.assert_not_called()


def test_search_tracks_forwards_album_country_and_duration_filters(
    mock_user: User,
) -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = mock_user

    track_repo = MagicMock(spec=TrackRepositoryPort)
    matched = Track(
        track_id=10,
        title="Digital Love",
        artist="Daft Punk",
        album="Discovery",
        duration_seconds=298,
        genre="Electronic",
        country="FR",
    )
    track_repo.find_by_filters.return_value = [matched]

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)
    res = use_case.execute(
        SearchTracksCommand(
            user_id=1,
            album="Discovery",
            country="FR",
            min_duration=200,
            max_duration=320,
        )
    )

    assert res == [matched]
    track_repo.find_by_filters.assert_called_once_with(
        artist=None,
        album="Discovery",
        genre=None,
        country="FR",
        year=None,
        min_duration_seconds=200,
        max_duration_seconds=320,
        query=None,
        min_rating=None,
        sort_by=None,
        include_deleted=False,
        block_explicit=mock_user.is_minor(),
        excluded_genre_terms=mock_user.restricted_genre_terms(),
        limit=50,
        offset=0,
    )


def test_search_tracks_forces_include_deleted_false_for_non_admin() -> None:
    user = User(
        user_id=1,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Regular User",
        age=25,
        plan_id=1,
        is_admin=False,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    deleted_track = Track(
        track_id=88,
        title="Removed Song",
        artist="Ghost Artist",
        duration_seconds=200,
        genre="Rock",
        is_deleted=True,
    )
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_filters.return_value = [deleted_track]

    use_case = SearchTracksUseCase(user_repo=user_repo, track_repo=track_repo)
    res = use_case.execute(
        SearchTracksCommand(
            user_id=1,
            query="Removed Song",
            include_deleted=True,
        )
    )

    assert res == []
    track_repo.find_by_filters.assert_called_once_with(
        artist=None,
        album=None,
        genre=None,
        country=None,
        year=None,
        min_duration_seconds=None,
        max_duration_seconds=None,
        query="Removed Song",
        min_rating=None,
        sort_by=None,
        include_deleted=False,
        block_explicit=False,
        excluded_genre_terms=(),
        limit=50,
        offset=0,
    )
