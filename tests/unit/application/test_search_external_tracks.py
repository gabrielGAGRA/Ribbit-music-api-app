"""Unit tests for SearchExternalTracksUseCase."""

from unittest.mock import MagicMock

from app.application.ports.repositories.track_repository import TrackRepositoryPort
from app.application.ports.services.music_service import (
    CatalogTrack,
    TrackCatalogPort,
    TrackPreview,
    TrackPreviewPort,
)
from app.application.use_cases.admin.search_external_tracks import (
    SearchExternalTracksUseCase,
    _build_queries,
)
from app.domain.exceptions import ExternalServiceError
from app.domain.models.track import Track


def test_build_queries_variants() -> None:
    assert _build_queries("  Song  ", "  Artist ") == (
        "track:Song artist:Artist",
        "Artist Song",
    )
    assert _build_queries("  Song  ", None) == ("Song", "Song")
    assert _build_queries("   ", "  Artist ") == ("artist:Artist", "Artist")


def test_execute_returns_empty_for_blank_inputs() -> None:
    track_repo = MagicMock(spec=TrackRepositoryPort)
    music_service = MagicMock(spec=TrackCatalogPort)
    preview_port = MagicMock(spec=TrackPreviewPort)
    use_case = SearchExternalTracksUseCase(
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )

    assert use_case.execute(title=None, artist=None) == []
    assert use_case.execute(title="   ", artist="  ") == []
    music_service.search_tracks.assert_not_called()
    preview_port.find_preview.assert_not_called()


def test_execute_maps_spotify_results_duration_fallbacks_and_preview_enrichment() -> (
    None
):
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_spotify_id.return_value = None
    track_repo.find_by_title_and_artist.return_value = None

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = [
        CatalogTrack(
            external_id="sp-1",
            title="Track One",
            artist="Artist One",
            album="Album One",
            preview_url=None,
            duration_ms=215_000,
            cover_url=None,
            release_year=2020,
            explicit=True,
        ),
        CatalogTrack(
            external_id=None,
            title=None,
            artist="   ",
            album=None,
            preview_url="https://cdn.example/existing.mp3",
            duration_ms=None,
            cover_url="https://cdn.example/existing.jpg",
            release_year=None,
            explicit=False,
        ),
    ]

    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.side_effect = [
        TrackPreview(
            external_id="it-1",
            title="Track One",
            artist="Artist One",
            preview_url="https://itunes.example/p1.mp3",
            cover_url="https://itunes.example/c1.jpg",
            genre="Synthpop",
            country="US",
            album="Preview Album",
            release_year=2021,
        ),
        ExternalServiceError("iTunes timeout"),
    ]

    use_case = SearchExternalTracksUseCase(
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )

    results = use_case.execute(title="Fallback Query", artist="Artist One", limit=5)

    assert len(results) == 2
    first, second = results

    assert first.title == "Track One"
    assert first.artist == "Artist One"
    assert first.duration_seconds == 215
    assert first.spotify_id == "sp-1"
    assert first.genre == "Synthpop"
    assert first.country == "US"
    assert first.album == "Album One"
    assert first.release_year == 2020
    assert first.cover_url == "https://itunes.example/c1.jpg"
    assert first.itunes_preview_url == "https://itunes.example/p1.mp3"
    assert first.explicit is True
    assert first.already_in_catalog is False

    assert second.title == "Fallback Query"
    assert second.artist == "Unknown Artist"
    assert second.duration_seconds == 180
    assert second.spotify_id is None
    assert second.genre == "Unknown"
    assert second.cover_url == "https://cdn.example/existing.jpg"
    assert second.itunes_preview_url == "https://cdn.example/existing.mp3"


def test_is_in_catalog_checks_spotify_id_then_title_and_artist() -> None:
    track_repo = MagicMock(spec=TrackRepositoryPort)
    dummy_track = Track(
        track_id=1,
        title="Song",
        artist="Artist",
        duration_seconds=180,
        genre="Pop",
    )
    use_case = SearchExternalTracksUseCase(track_repo=track_repo)

    track_repo.find_by_spotify_id.return_value = dummy_track
    assert (
        use_case._is_in_catalog(title="Song", artist="Artist", spotify_id="sp-123")
        is True
    )
    track_repo.find_by_title_and_artist.assert_not_called()

    track_repo.find_by_spotify_id.return_value = None
    track_repo.find_by_title_and_artist.return_value = dummy_track
    assert (
        use_case._is_in_catalog(title="Song", artist="Artist", spotify_id="sp-999")
        is True
    )
    track_repo.find_by_title_and_artist.assert_called_once_with("Song", "Artist")

    track_repo.find_by_title_and_artist.return_value = None
    assert (
        use_case._is_in_catalog(title="Other", artist="Artist", spotify_id=None)
        is False
    )


def test_execute_falls_back_to_itunes_when_music_service_none_empty_or_raises() -> None:
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_title_and_artist.return_value = None

    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.return_value = TrackPreview(
        external_id="it-99",
        title=None,
        artist=None,
        preview_url="https://itunes.example/99.mp3",
        cover_url="",
        genre=None,
        country="BR",
        album="Itunes Album",
        release_year=2022,
    )

    uc_none = SearchExternalTracksUseCase(
        track_repo=track_repo, music_service=None, track_preview_port=preview_port
    )
    res_none = uc_none.execute(title="My Song", artist="My Artist")
    assert len(res_none) == 1
    assert res_none[0].title == "My Song"
    assert res_none[0].artist == "My Artist"
    assert res_none[0].duration_seconds == 180
    assert res_none[0].genre == "Unknown"
    assert res_none[0].cover_url is None
    assert res_none[0].itunes_preview_url == "https://itunes.example/99.mp3"

    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.return_value = []
    uc_empty = SearchExternalTracksUseCase(
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )
    assert len(uc_empty.execute(title="My Song")) == 1

    music_service.search_tracks.side_effect = ExternalServiceError("Spotify down")
    uc_raises = SearchExternalTracksUseCase(
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )
    assert len(uc_raises.execute(artist="My Artist")) == 1


def test_execute_returns_empty_when_both_providers_fail() -> None:
    track_repo = MagicMock(spec=TrackRepositoryPort)
    music_service = MagicMock(spec=TrackCatalogPort)
    music_service.search_tracks.side_effect = ExternalServiceError("Spotify down")
    preview_port = MagicMock(spec=TrackPreviewPort)
    preview_port.find_preview.side_effect = ExternalServiceError("iTunes down")

    use_case = SearchExternalTracksUseCase(
        track_repo=track_repo,
        music_service=music_service,
        track_preview_port=preview_port,
    )

    assert use_case.execute(title="Song", artist="Artist") == []
