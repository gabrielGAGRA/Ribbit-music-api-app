"""Unit tests for SaveQueueTrackUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos.jam_dtos import SaveQueueTrackCommand
from app.application.ports.repositories.interaction_repository import (
    InteractionRepositoryPort,
)
from app.application.ports.repositories.jam_repository import JamRepositoryPort
from app.application.ports.repositories.playlist_repository import (
    PlaylistRepositoryPort,
)
from app.application.ports.repositories.track_repository import TrackRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.use_cases.jam.save_queue_track import SaveQueueTrackUseCase
from app.domain.exceptions import (
    BusinessRuleViolationError,
    EntityNotFoundError,
    PermissionDeniedError,
)
from app.domain.models import (
    InteractionAction,
    Jam,
    JamQueueItem,
    Playlist,
    Track,
    User,
)


def test_save_queue_track_saves_to_liked_and_adds_to_playlist() -> None:
    user = User(
        user_id=1,
        email="participant@ribbit.com",
        password_hash="pw",
        display_name="Participant",
        age=25,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=2, room_name="Jam", is_active=True)
    q_item = JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)
    track = Track(
        track_id=50,
        title="Cool Track",
        artist="Artist",
        duration_seconds=180,
        genre="Pop",
    )
    playlist = Playlist(playlist_id=20, user_id=1, name="My Jam Saves")

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [q_item]

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    interaction_repo = MagicMock(spec=InteractionRepositoryPort)
    playlist_repo = MagicMock(spec=PlaylistRepositoryPort)
    playlist_repo.find_by_id.return_value = playlist

    use_case = SaveQueueTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        interaction_repo=interaction_repo,
        playlist_repo=playlist_repo,
    )
    cmd = SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50, playlist_id=20)
    result = use_case.execute(cmd)

    assert result is True
    interaction_repo.save.assert_called_once()
    saved_interaction = interaction_repo.save.call_args[0][0]
    assert saved_interaction.user_id == 1
    assert saved_interaction.track_id == 50
    assert saved_interaction.action == InteractionAction.SUPERLIKE
    playlist_repo.save.assert_called_once()


def test_save_queue_track_not_in_queue_raises_entity_not_found() -> None:
    user = User(
        user_id=1,
        email="participant@ribbit.com",
        password_hash="pw",
        display_name="Participant",
        age=25,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=2, room_name="Jam", is_active=True)

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = []

    use_case = SaveQueueTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
        interaction_repo=MagicMock(spec=InteractionRepositoryPort),
    )
    with pytest.raises(
        EntityNotFoundError, match="Track does not belong to this Jam room queue"
    ):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=999))


def test_save_queue_track_requires_spotify_premium() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@ribbit.com",
        password_hash="pw",
        display_name="Free",
        age=25,
        plan_id=1,
        spotify_id="spot_1",
        spotify_premium=False,
    )
    use_case = SaveQueueTrackUseCase(
        jam_repo=MagicMock(spec=JamRepositoryPort),
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
        interaction_repo=MagicMock(spec=InteractionRepositoryPort),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))
    assert exc_info.value.details.get("rule_name") == "spotify_premium_required"


def test_save_queue_track_requires_spotify_connection_when_unlinked() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@ribbit.com",
        password_hash="pw",
        display_name="Free",
        age=25,
        plan_id=1,
        spotify_id=None,
        spotify_premium=False,
    )
    use_case = SaveQueueTrackUseCase(
        jam_repo=MagicMock(spec=JamRepositoryPort),
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
        interaction_repo=MagicMock(spec=InteractionRepositoryPort),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))
    assert exc_info.value.details.get("rule_name") == "spotify_connection_required"


def _adult_user(user_id: int = 1) -> User:
    return User(
        user_id=user_id,
        email=f"u{user_id}@ribbit.com",
        password_hash="pw",
        display_name=f"User {user_id}",
        age=25,
        plan_id=1,
        spotify_premium=True,
    )


def test_save_queue_track_positional_params_and_missing_args_error() -> None:
    user = _adult_user(1)
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    track = Track(
        track_id=50,
        title="Cool Track",
        artist="Artist",
        duration_seconds=180,
        genre="Pop",
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [
        JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)
    ]
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track
    interaction_repo = MagicMock(spec=InteractionRepositoryPort)

    use_case = SaveQueueTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        interaction_repo=interaction_repo,
        playlist_repo=None,
    )

    with pytest.raises(ValueError, match="user_id and track_id must be provided"):
        use_case.execute(10)

    with pytest.raises(ValueError, match="user_id and track_id must be provided"):
        use_case.execute(10, 1)

    # playlist_repo=None with playlist_id provided skips playlist save gracefully
    assert use_case.execute(10, 1, 50, 99) is True
    interaction_repo.save.assert_called_once()


def test_save_queue_track_playlist_missing_and_non_owner_errors() -> None:
    user = _adult_user(1)
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
    )
    track = Track(
        track_id=50,
        title="Cool Track",
        artist="Artist",
        duration_seconds=180,
        genre="Pop",
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = []
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track
    playlist_repo = MagicMock(spec=PlaylistRepositoryPort)

    use_case = SaveQueueTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        interaction_repo=MagicMock(spec=InteractionRepositoryPort),
        playlist_repo=playlist_repo,
    )

    playlist_repo.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError, match="Playlist not found"):
        use_case.execute(
            SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50, playlist_id=20)
        )

    playlist_repo.find_by_id.return_value = Playlist(
        playlist_id=20, user_id=999, name="Other User Playlist"
    )
    with pytest.raises(PermissionDeniedError, match="does not belong to this user"):
        use_case.execute(
            SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50, playlist_id=20)
        )


def test_save_queue_track_user_jam_participant_track_and_restriction_errors() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    jam_repo = MagicMock(spec=JamRepositoryPort)
    track_repo = MagicMock(spec=TrackRepositoryPort)

    use_case = SaveQueueTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
        interaction_repo=MagicMock(spec=InteractionRepositoryPort),
    )

    # Missing user
    user_repo.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError, match="User with ID 1 not found"):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))

    # Inactive/missing jam
    user_repo.find_by_id.return_value = _adult_user(1)
    jam_repo.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError, match="Jam room not found or inactive"):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))

    # Non-participant
    jam_repo.find_by_id.return_value = Jam(
        jam_id=10, host_user_id=2, room_name="Jam", is_active=True
    )
    jam_repo.is_participant.return_value = False
    with pytest.raises(PermissionDeniedError, match="not a participant"):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))

    # Deleted/missing track
    jam_repo.is_participant.return_value = True
    jam_repo.list_queue.return_value = [
        JamQueueItem(jam_id=10, track_id=50, initial_vote_points=1)
    ]
    track_repo.find_by_id.return_value = Track(
        track_id=50,
        title="Deleted",
        artist="Artist",
        duration_seconds=180,
        genre="Pop",
        is_deleted=True,
    )
    with pytest.raises(EntityNotFoundError, match="Track not found or inactive"):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))

    # Minor/blocked restriction
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Minor",
        age=15,
        plan_id=1,
        spotify_premium=True,
    )
    track_repo.find_by_id.return_value = Track(
        track_id=50,
        title="Explicit",
        artist="Artist",
        duration_seconds=180,
        genre="Rap",
        explicit=True,
    )
    with pytest.raises(BusinessRuleViolationError, match="underage"):
        use_case.execute(SaveQueueTrackCommand(jam_id=10, user_id=1, track_id=50))
