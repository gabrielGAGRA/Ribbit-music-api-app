"""Unit tests for Pond (Jam) integration with SpotifyHostQueuePort."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos.jam_dtos import (
    VoteJamTrackCommand,
    VoteSkipJamTrackCommand,
)
from app.application.ports.repositories.jam_repository import JamRepositoryPort
from app.application.ports.repositories.track_repository import TrackRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.ports.services.spotify import SpotifyHostQueuePort
from app.application.use_cases.jam.advance_jam_playback import (
    AdvanceJamPlaybackUseCase,
)
from app.application.use_cases.jam.vote_jam_track import VoteJamTrackUseCase
from app.application.use_cases.jam.vote_skip_jam_track import (
    VoteSkipJamTrackUseCase,
)
from app.domain.exceptions import ExternalServiceError, PermissionDeniedError
from app.domain.models.jam import Jam, JamQueueItem
from app.domain.models.track import Track
from app.domain.models.user import User


def _user(user_id: int, *, with_tokens: bool = False) -> User:
    return User(
        user_id=user_id,
        email=f"u{user_id}@test.com",
        password_hash="pw",
        display_name=f"User {user_id}",
        age=25,
        plan_id=1,
        spotify_id=f"sp_{user_id}",
        spotify_premium=True,
        spotify_refresh_token=f"ref_{user_id}" if with_tokens else None,
    )


def _track(track_id: int, spotify_id: str | None = "sp_track_1") -> Track:
    return Track(
        track_id=track_id,
        title="Track One",
        artist="Artist",
        album="Album",
        duration_seconds=180,
        genre="Pop",
        spotify_id=spotify_id,
    )


def test_vote_jam_track_starts_first_track_only_and_keeps_queue_in_app() -> None:
    host = _user(1, with_tokens=True)
    guest = _user(2, with_tokens=False)
    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    track = _track(50, "4uLU6hMCjMI75M1A2tKUQC")
    queued_first = JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [queued_first]
    jam_repo.find_queue_item.side_effect = [
        None,
        JamQueueItem(jam_id=10, track_id=51, initial_vote_points=1),
    ]
    jam_repo.save_queue_item.side_effect = lambda item: item
    jam_repo.save.side_effect = lambda j: j

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = lambda uid: host if uid == 1 else guest

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)
    use_case = VoteJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
    )

    use_case.execute(
        VoteJamTrackCommand(jam_id=10, user_id=2, track_id=50, action="like")
    )
    use_case.execute(
        VoteJamTrackCommand(jam_id=10, user_id=2, track_id=51, action="like")
    )

    spotify_queue.enqueue_track.assert_not_called()
    spotify_queue.start_track.assert_called_once_with(
        host, "spotify:track:4uLU6hMCjMI75M1A2tKUQC"
    )


def test_vote_jam_track_falls_back_gracefully_on_non_premium_spotify_error() -> None:
    host = _user(1, with_tokens=True)
    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    track = _track(50, "abc")

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [
        JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)
    ]
    jam_repo.find_queue_item.return_value = None
    jam_repo.save_queue_item.side_effect = lambda item: item
    jam_repo.save.side_effect = lambda j: j

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)
    spotify_queue.start_track.side_effect = ExternalServiceError(
        "No active device", service_name="Spotify"
    )

    use_case = VoteJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
    )

    item = use_case.execute(
        VoteJamTrackCommand(jam_id=10, user_id=1, track_id=50, action="like")
    )
    assert item.track_id == 50
    assert host.spotify_premium is True


def test_vote_jam_track_downgrades_host_on_spotify_premium_required() -> None:
    host = _user(1, with_tokens=True)
    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    track = _track(50, "abc")

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [
        JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)
    ]
    jam_repo.find_queue_item.return_value = None
    jam_repo.save_queue_item.side_effect = lambda item: item
    jam_repo.save.side_effect = lambda j: j

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host
    user_repo.save.side_effect = lambda u: u

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)
    spotify_queue.start_track.side_effect = PermissionDeniedError(
        "Premium required", details={"rule_name": "spotify_premium_required"}
    )

    use_case = VoteJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
    )

    with pytest.raises(PermissionDeniedError):
        use_case.execute(
            VoteJamTrackCommand(jam_id=10, user_id=1, track_id=50, action="like")
        )

    assert host.spotify_premium is False
    user_repo.save.assert_called_once_with(host)


def test_advance_and_skip_threshold_sync_to_spotify_owner() -> None:
    host = _user(1, with_tokens=True)
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_code="123456",
        room_name="Pond",
        current_track_id=50,
        skip_votes_threshold=1,
    )
    next_track = _track(51, "next_sp_id")
    queue_item = JamQueueItem(jam_id=10, track_id=51, initial_vote_points=3)

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [queue_item]
    jam_repo.count_skip_votes.return_value = 1
    jam_repo.save.side_effect = lambda j: j
    del jam_repo.advance_playback

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = next_track

    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)

    advance_uc = AdvanceJamPlaybackUseCase(
        jam_repo=jam_repo,
        track_repo=track_repo,
        user_repo=user_repo,
        spotify_queue=spotify_queue,
    )
    advance_uc.execute(jam_id=10, requester_user_id=1)

    skip_uc = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
    )
    skip_uc.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=1, track_id=51))

    assert spotify_queue.start_track.call_count == 2
    spotify_queue.start_track.assert_called_with(host, "spotify:track:next_sp_id")


def test_vote_jam_track_resolves_missing_spotify_id_via_track_catalog() -> None:
    from types import SimpleNamespace

    from app.application.ports.services.music_service import TrackCatalogPort

    host = _user(1, with_tokens=True)
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Pond",
        room_code="ROOM10",
        is_active=True,
        current_track_id=None,
    )
    track = Track(
        track_id=77,
        title="Hey Bo Diddley",
        artist="Bo Diddley",
        genre="Rock",
        duration_seconds=180,
        spotify_id=None,
    )
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [
        JamQueueItem(jam_id=10, track_id=77, initial_vote_points=1)
    ]
    jam_repo.find_queue_item.return_value = None
    jam_repo.save_queue_item.return_value = JamQueueItem(
        jam_id=10, track_id=77, initial_vote_points=1
    )
    jam_repo.save.side_effect = lambda j: j
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track
    track_catalog = MagicMock(spec=TrackCatalogPort)
    track_catalog.search_tracks.return_value = [
        SimpleNamespace(external_id="resolved_sp_77")
    ]
    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)

    use_case = VoteJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
        track_catalog=track_catalog,
    )
    use_case.execute(
        VoteJamTrackCommand(jam_id=10, user_id=1, track_id=77, action="like")
    )

    track_catalog.search_tracks.assert_called_once_with(
        "Hey Bo Diddley Bo Diddley", limit=1
    )
    track_repo.save.assert_called_once_with(track)
    spotify_queue.enqueue_track.assert_not_called()
    spotify_queue.start_track.assert_called_once_with(
        host, "spotify:track:resolved_sp_77"
    )


def test_get_jam_state_auto_advances_when_track_duration_elapsed() -> None:
    from datetime import UTC, datetime, timedelta

    from app.application.use_cases.jam.get_jam_state import GetJamStateUseCase

    host = _user(1, with_tokens=True)
    current_track = _track(50, "curr_sp")
    next_track = _track(51, "next_sp")
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Pond",
        room_code="ROOM10",
        is_active=True,
        current_track_id=50,
        current_track_started_at=datetime.now(UTC) - timedelta(seconds=200),
    )
    next_item = JamQueueItem(jam_id=10, track_id=51, initial_vote_points=3)

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.list_queue.side_effect = [[next_item], []]
    jam_repo.save.side_effect = lambda j: j
    jam_repo.count_skip_votes.return_value = 0

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.side_effect = lambda tid: (
        current_track if tid == 50 else next_track
    )
    track_repo.find_by_ids.return_value = {51: next_track}

    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)
    use_case = GetJamStateUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        spotify_queue=spotify_queue,
    )

    result = use_case.execute(jam_id=10, user_id=1)

    assert result.jam.current_track_id == 51
    assert result.jam.accumulated_duration_seconds == 180
    assert result.current_track == next_track
    assert result.queue == []
    spotify_queue.start_track.assert_called_once_with(host, "spotify:track:next_sp")


def test_resolve_track_uri_handles_whitespace_blank_metadata_and_errors() -> None:
    from types import SimpleNamespace

    from app.application.ports.services.music_service import TrackCatalogPort
    from app.application.use_cases.jam._spotify_sync import (
        _resolve_track_uri,
        _track_spotify_uri,
    )

    assert _track_spotify_uri(None) is None
    assert _track_spotify_uri(_track(1, "   ")) is None
    assert _track_spotify_uri(_track(2, "spotify:track:abc")) == "spotify:track:abc"

    assert _resolve_track_uri(None) is None
    assert _resolve_track_uri(_track(3, None), track_catalog=None) is None

    blank_track = Track(
        track_id=4,
        title="   ",
        artist="  ",
        duration_seconds=180,
        genre="Pop",
        spotify_id=None,
    )
    catalog = MagicMock(spec=TrackCatalogPort)
    assert _resolve_track_uri(blank_track, track_catalog=catalog) is None
    catalog.search_tracks.assert_not_called()

    track = _track(5, None)
    catalog.search_tracks.side_effect = ExternalServiceError(
        "timeout", service_name="Spotify"
    )
    assert _resolve_track_uri(track, track_catalog=catalog) is None

    catalog.search_tracks.side_effect = None
    catalog.search_tracks.return_value = []
    assert _resolve_track_uri(track, track_catalog=catalog) is None

    catalog.search_tracks.return_value = [SimpleNamespace(external_id="   ")]
    assert _resolve_track_uri(track, track_catalog=catalog) is None

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.save.side_effect = RuntimeError("db locked")
    catalog.search_tracks.return_value = [SimpleNamespace(external_id="sp_saved_5")]
    uri = _resolve_track_uri(track, track_repo=track_repo, track_catalog=catalog)
    assert uri == "spotify:track:sp_saved_5"
    track_repo.save.assert_called_once_with(track)


def test_run_for_host_skips_when_dependencies_host_or_tokens_missing() -> None:
    from app.application.use_cases.jam._spotify_sync import _run_for_host

    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    action = MagicMock()
    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)
    user_repo = MagicMock(spec=UserRepositoryPort)

    _run_for_host(None, user_repo, jam, action)
    _run_for_host(spotify_queue, None, jam, action)

    user_repo.find_by_id.return_value = None
    _run_for_host(spotify_queue, user_repo, jam, action)

    user_repo.find_by_id.return_value = _user(1, with_tokens=False)
    _run_for_host(spotify_queue, user_repo, jam, action)

    action.assert_not_called()


def test_sync_enqueue_track_early_returns_and_happy_path() -> None:
    from app.application.use_cases.jam._spotify_sync import sync_enqueue_track

    host = _user(1, with_tokens=True)
    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host
    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)

    sync_enqueue_track(None, user_repo, jam, _track(1, "abc"))
    sync_enqueue_track(spotify_queue, user_repo, jam, _track(2, None))
    spotify_queue.enqueue_track.assert_not_called()

    sync_enqueue_track(spotify_queue, user_repo, jam, _track(3, "xyz"))
    spotify_queue.enqueue_track.assert_called_once_with(host, "spotify:track:xyz")


def test_sync_advance_track_early_return_and_skip_to_next_when_no_winner() -> None:
    from app.application.use_cases.jam._spotify_sync import sync_advance_track

    host = _user(1, with_tokens=True)
    jam = Jam(jam_id=10, host_user_id=1, room_code="123456", room_name="Pond")
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host
    track_repo = MagicMock(spec=TrackRepositoryPort)
    spotify_queue = MagicMock(spec=SpotifyHostQueuePort)

    sync_advance_track(None, user_repo, jam, track_repo, None)
    spotify_queue.skip_to_next.assert_not_called()

    sync_advance_track(spotify_queue, user_repo, jam, track_repo, None)
    spotify_queue.skip_to_next.assert_called_once_with(host)
    spotify_queue.start_track.assert_not_called()
