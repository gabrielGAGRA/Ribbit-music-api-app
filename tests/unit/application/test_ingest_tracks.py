"""Unit tests for IngestTracksFromCatalogUseCase."""

import sqlite3
from unittest.mock import MagicMock
lazy from collections.abc import Iterator

import pytest

from app.application.ports.services.catalog_source import (
    CatalogSourceTrack,
    TrackCatalogFilePort,
)
from app.application.use_cases.admin.ingest_tracks import (
    IngestTracksFromCatalogUseCase,
)
from app.infrastructure.repositories.connection import SCHEMA_PATH
from app.infrastructure.repositories.track_repository import SQLiteTrackRepository


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        yield connection
    finally:
        connection.close()


def test_ingest_tracks_inserts_new_tracks_into_empty_repo(
    conn: sqlite3.Connection,
) -> None:
    repo = SQLiteTrackRepository(conn)

    mock_catalog = MagicMock(spec=TrackCatalogFilePort)
    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song A",
            artist="Artist 1",
            duration_seconds=200,
            genre="Rock",
            album="Album 1",
            cover_url="https://example.com/cover1.jpg",
            spotify_id="spotify-1",
        ),
        CatalogSourceTrack(
            title="Song B",
            artist="Artist 2",
            duration_seconds=180,
            genre="Pop",
        ),
    ]

    use_case = IngestTracksFromCatalogUseCase(
        track_repo=repo,
        catalog_file_port=mock_catalog,
    )

    result = use_case.execute()

    assert result.total_processed == 2
    assert result.inserted == 2
    assert result.updated == 0

    assert repo.count_all() == 2
    track_a = repo.find_by_spotify_id("spotify-1")
    assert track_a is not None
    assert track_a.title == "Song A"
    assert track_a.artist == "Artist 1"
    assert track_a.album == "Album 1"
    assert track_a.cover_url == "https://example.com/cover1.jpg"

    track_b = repo.find_by_title_and_artist("Song B", "Artist 2")
    assert track_b is not None
    assert track_b.genre == "Pop"


def test_ingest_tracks_idempotent_and_updates_missing_metadata(
    conn: sqlite3.Connection,
) -> None:
    repo = SQLiteTrackRepository(conn)

    mock_catalog = MagicMock(spec=TrackCatalogFilePort)
    # First batch: minimal metadata
    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song A",
            artist="Artist 1",
            duration_seconds=200,
            genre="Rock",
            spotify_id="spotify-1",
        ),
    ]

    use_case = IngestTracksFromCatalogUseCase(
        track_repo=repo,
        catalog_file_port=mock_catalog,
    )
    res1 = use_case.execute()
    assert res1.inserted == 1
    assert res1.updated == 0

    # Second batch: same song, now with cover and itunes preview enriched
    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song A",
            artist="Artist 1",
            duration_seconds=200,
            genre="Rock",
            spotify_id="spotify-1",
            cover_url="https://example.com/new_cover.jpg",
            itunes_preview_url="https://example.com/new_preview.mp3",
        ),
    ]

    res2 = use_case.execute()
    assert res2.inserted == 0
    assert res2.updated == 1
    assert repo.count_all() == 1

    updated = repo.find_by_spotify_id("spotify-1")
    assert updated is not None
    assert updated.cover_url == "https://example.com/new_cover.jpg"
    assert updated.itunes_preview_url == "https://example.com/new_preview.mp3"


def test_ingest_tracks_updates_missing_genre(conn: sqlite3.Connection) -> None:
    repo = SQLiteTrackRepository(conn)

    mock_catalog = MagicMock(spec=TrackCatalogFilePort)
    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song No Genre",
            artist="Artist X",
            duration_seconds=200,
            genre=None,
            spotify_id="spot-x",
        ),
    ]

    use_case = IngestTracksFromCatalogUseCase(
        track_repo=repo,
        catalog_file_port=mock_catalog,
    )
    res1 = use_case.execute()
    assert res1.inserted == 1

    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song No Genre",
            artist="Artist X",
            duration_seconds=200,
            genre="Synthwave",
            spotify_id="spot-x",
        ),
    ]
    res2 = use_case.execute()
    assert res2.updated == 1

    track = repo.find_by_spotify_id("spot-x")
    assert track is not None
    assert track.genre == "Synthwave"


def test_ingest_tracks_updates_unknown_genre_and_retains_known_genre(
    conn: sqlite3.Connection,
) -> None:
    repo = SQLiteTrackRepository(conn)

    mock_catalog = MagicMock(spec=TrackCatalogFilePort)
    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song Unknown Genre",
            artist="Artist U",
            duration_seconds=200,
            genre="Unknown",
            spotify_id="spot-u",
        ),
    ]

    use_case = IngestTracksFromCatalogUseCase(
        track_repo=repo,
        catalog_file_port=mock_catalog,
    )
    res1 = use_case.execute()
    assert res1.inserted == 1

    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song Unknown Genre",
            artist="Artist U",
            duration_seconds=200,
            genre="Synthwave",
            spotify_id="spot-u",
        ),
    ]
    res2 = use_case.execute()
    assert res2.updated == 1

    track = repo.find_by_spotify_id("spot-u")
    assert track is not None
    assert track.genre == "Synthwave"

    mock_catalog.fetch_tracks.return_value = [
        CatalogSourceTrack(
            title="Song Unknown Genre",
            artist="Artist U",
            duration_seconds=200,
            genre="Unknown",
            spotify_id="spot-u",
        ),
    ]
    res3 = use_case.execute()
    assert res3.updated == 0
    track_after = repo.find_by_spotify_id("spot-u")
    assert track_after is not None
    assert track_after.genre == "Synthwave"


def test_ingest_tracks_batch_fast_path_uses_iter_track_batches_and_bulk_upsert() -> (
    None
):
    batch_1 = [
        CatalogSourceTrack(
            title="Batch Song 1",
            artist="Artist 1",
            duration_seconds=190,
            genre=None,
            spotify_id="sp-b1",
            explicit=True,
        ),
    ]
    batch_2 = [
        CatalogSourceTrack(
            title="Batch Song 2",
            artist="Artist 2",
            duration_seconds=210,
            genre="Jazz",
            spotify_id="sp-b2",
        ),
        CatalogSourceTrack(
            title="Batch Song 3",
            artist="Artist 3",
            duration_seconds=220,
            genre="Pop",
            spotify_id="sp-b3",
        ),
    ]

    catalog_port = MagicMock()
    catalog_port.iter_track_batches.return_value = iter([batch_1, batch_2])

    track_repo = MagicMock()
    track_repo.bulk_upsert_tracks.side_effect = [(1, 0), (1, 1)]

    use_case = IngestTracksFromCatalogUseCase(
        track_repo=track_repo,
        catalog_file_port=catalog_port,
    )
    result = use_case.execute()

    assert result.total_processed == 3
    assert result.inserted == 2
    assert result.updated == 1
    assert track_repo.bulk_upsert_tracks.call_count == 2
    first_call_tracks = track_repo.bulk_upsert_tracks.call_args_list[0].args[0]
    assert first_call_tracks[0].genre == "Unknown"
    assert first_call_tracks[0].explicit is True
    catalog_port.fetch_tracks.assert_not_called()
