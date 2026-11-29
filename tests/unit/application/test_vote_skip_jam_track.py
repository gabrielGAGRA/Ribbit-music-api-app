"""Unit tests for VoteSkipJamTrackUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos.jam_dtos import VoteSkipJamTrackCommand
from app.application.ports.repositories.jam_repository import JamRepositoryPort
from app.application.ports.repositories.track_repository import TrackRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.use_cases.jam.vote_skip_jam_track import VoteSkipJamTrackUseCase
from app.domain.exceptions import (
    BusinessRuleViolationError,
    EntityNotFoundError,
    PermissionDeniedError,
)
from app.domain.models.jam import Jam, JamQueueItem
from app.domain.models.track import Track
from app.domain.models.user import User


def test_vote_skip_jam_track_decrements_points_and_saves() -> None:
    user = User(
        user_id=1,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Frog",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    track = Track(
        track_id=100,
        title="Song",
        artist="Artist",
        duration_seconds=180,
        genre="Rock",
    )
    queue_item = JamQueueItem(jam_id=10, track_id=100, initial_vote_points=3)

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.find_queue_item.return_value = queue_item
    jam_repo.save_queue_item.side_effect = lambda item: item

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1)

    result = use_case.execute(command)

    assert result is queue_item
    assert result.vote_points == 2
    jam_repo.save_queue_item.assert_called_once_with(queue_item)


def test_vote_skip_jam_track_not_in_queue_raises_entity_not_found() -> None:
    user = User(
        user_id=1,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Frog",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    track = Track(
        track_id=100,
        title="Song",
        artist="Artist",
        duration_seconds=180,
        genre="Rock",
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.find_queue_item.return_value = None

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1)

    with pytest.raises(EntityNotFoundError, match="not currently in the jam queue"):
        use_case.execute(command)


def test_vote_skip_jam_track_minor_on_explicit_track_raises_business_rule_error() -> (
    None
):
    minor = User(
        user_id=2,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Tadpole",
        age=16,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    explicit_track = Track(
        track_id=100,
        title="Explicit",
        artist="Artist",
        duration_seconds=180,
        genre="Rap",
        explicit=True,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = minor

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = explicit_track

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=2)

    with pytest.raises(BusinessRuleViolationError, match="underage"):
        use_case.execute(command)


def test_vote_skip_jam_track_user_not_found_raises_entity_not_found() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = None

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=MagicMock(spec=JamRepositoryPort),
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=999)

    with pytest.raises(EntityNotFoundError, match="User with ID 999 not found"):
        use_case.execute(command)


def test_vote_skip_jam_track_inactive_jam_raises_entity_not_found() -> None:
    user = User(
        user_id=1,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Frog",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )
    inactive_jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=False)

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = inactive_jam

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1)

    with pytest.raises(EntityNotFoundError, match="Jam room not found or inactive"):
        use_case.execute(command)


def test_vote_skip_jam_track_deleted_track_raises_entity_not_found() -> None:
    user = User(
        user_id=1,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Frog",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    deleted_track = Track(
        track_id=100,
        title="Deleted",
        artist="Artist",
        duration_seconds=180,
        genre="Rock",
        is_deleted=True,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = deleted_track

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    command = VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1)

    with pytest.raises(EntityNotFoundError, match="Track not found or inactive"):
        use_case.execute(command)


def test_vote_skip_jam_track_requires_spotify_premium() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@ribbit.com",
        password_hash="pw",
        display_name="Free",
        age=22,
        plan_id=1,
        spotify_id="spot_1",
        spotify_premium=False,
    )
    use_case = VoteSkipJamTrackUseCase(
        jam_repo=MagicMock(spec=JamRepositoryPort),
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1))
    assert exc_info.value.details.get("rule_name") == "spotify_premium_required"


def test_vote_skip_jam_track_requires_spotify_connection_when_unlinked() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@ribbit.com",
        password_hash="pw",
        display_name="Free",
        age=22,
        plan_id=1,
        spotify_id=None,
        spotify_premium=False,
    )
    use_case = VoteSkipJamTrackUseCase(
        jam_repo=MagicMock(spec=JamRepositoryPort),
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, track_id=100, user_id=1))
    assert exc_info.value.details.get("rule_name") == "spotify_connection_required"


def _adult_user(user_id: int = 1) -> User:
    return User(
        user_id=user_id,
        email=f"u{user_id}@ribbit.com",
        password_hash="pw",
        display_name=f"Frog {user_id}",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )


def test_vote_skip_jam_track_positional_params_and_missing_user_id_error() -> None:
    user = _adult_user(1)
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)
    track = Track(
        track_id=100, title="Song", artist="Artist", duration_seconds=180, genre="Rock"
    )
    queue_item = JamQueueItem(jam_id=10, track_id=100, initial_vote_points=3)

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.find_queue_item.return_value = queue_item
    jam_repo.save_queue_item.side_effect = lambda item: item
    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = track

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo, user_repo=user_repo, track_repo=track_repo
    )

    with pytest.raises(ValueError, match="user_id must be provided"):
        use_case.execute(10)

    result = use_case.execute(10, 1, 100)
    assert result.vote_points == 2


def test_vote_skip_jam_track_non_participant_raises_permission_denied() -> None:
    user = _adult_user(99)
    jam = Jam(jam_id=10, host_user_id=1, room_name="Jam", is_active=True)

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = False

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )

    with pytest.raises(PermissionDeniedError, match="Participant only"):
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=99, track_id=100))


def test_vote_skip_jam_track_no_current_and_no_target_track_raises_business_rule() -> (
    None
):
    user = _adult_user(1)
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=None,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=MagicMock(spec=TrackRepositoryPort),
    )

    with pytest.raises(BusinessRuleViolationError, match="No track currently playing"):
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=1, track_id=None))


def test_vote_skip_current_track_guards_mismatch_missing_and_restricted() -> None:
    adult = _adult_user(1)
    minor = User(
        user_id=2,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Tadpole",
        age=15,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.find_by_id.return_value = jam
    jam_repo.is_participant.return_value = True
    track_repo = MagicMock(spec=TrackRepositoryPort)

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo, user_repo=user_repo, track_repo=track_repo
    )

    user_repo.find_by_id.return_value = adult
    with pytest.raises(
        BusinessRuleViolationError, match="must be on the current track"
    ):
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=1, track_id=999))

    track_repo.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError, match="Active track not found"):
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=1, track_id=50))

    track_repo.find_by_id.return_value = Track(
        track_id=50,
        title="Explicit",
        artist="Artist",
        duration_seconds=180,
        genre="Rap",
        explicit=True,
    )
    user_repo.find_by_id.return_value = minor
    with pytest.raises(BusinessRuleViolationError, match="underage"):
        use_case.execute(VoteSkipJamTrackCommand(jam_id=10, user_id=2, track_id=50))


def test_vote_skip_advance_deactivates_on_max_duration_and_clears_empty_queue() -> None:
    host = _adult_user(1)
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = host

    track_repo = MagicMock(spec=TrackRepositoryPort)
    track_repo.find_by_id.return_value = Track(
        track_id=50, title="Long", artist="A", duration_seconds=200, genre="Rock"
    )

    jam_repo = MagicMock(spec=JamRepositoryPort)
    jam_repo.is_participant.return_value = True
    jam_repo.count_skip_votes.return_value = 1
    jam_repo.save.side_effect = lambda j: j

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=jam_repo, user_repo=user_repo, track_repo=track_repo
    )

    # Missing jam_id in _advance
    with pytest.raises(EntityNotFoundError, match="Jam ID is missing"):
        use_case._advance(Jam(jam_id=None, host_user_id=1, room_name="NoID"))

    # Max duration reached -> jam deactivated
    max_jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
        duration_minutes=5,
        accumulated_duration_seconds=150,
        skip_votes_threshold=1,
    )
    jam_repo.find_by_id.return_value = max_jam
    res_max = use_case.execute(
        VoteSkipJamTrackCommand(jam_id=10, user_id=1, track_id=50)
    )
    assert res_max.advanced is True
    assert res_max.is_active is False
    assert max_jam.current_track_id is None
    assert max_jam.current_track_started_at is None

    # Empty queue -> clears current track while keeping jam active
    empty_jam = Jam(
        jam_id=11,
        host_user_id=1,
        room_name="Jam2",
        is_active=True,
        current_track_id=50,
        duration_minutes=60,
        accumulated_duration_seconds=0,
        skip_votes_threshold=1,
    )
    jam_repo.find_by_id.return_value = empty_jam
    jam_repo.list_queue.return_value = []
    res_empty = use_case.execute(
        VoteSkipJamTrackCommand(jam_id=11, user_id=1, track_id=50)
    )
    assert res_empty.advanced is True
    assert res_empty.is_active is True
    assert empty_jam.current_track_id is None
    assert empty_jam.current_track_started_at is None
