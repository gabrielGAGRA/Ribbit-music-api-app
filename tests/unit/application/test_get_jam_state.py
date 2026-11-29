"""Unit tests for GetJamStateUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.use_cases.jam.get_jam_state import GetJamStateUseCase
from app.domain.exceptions import EntityNotFoundError, PermissionDeniedError
from app.domain.models import Jam, JamQueueItem, Track, User


def test_get_jam_state_batch_fetches_tracks() -> None:
    user = User(
        user_id=1,
        email="adult@test.com",
        password_hash="pw",
        display_name="Adult",
        age=20,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Rock Jam",
        is_active=True,
        current_track_id=101,
    )
    q1 = JamQueueItem(jam_id=10, track_id=201, initial_vote_points=5)
    q2 = JamQueueItem(jam_id=10, track_id=202, initial_vote_points=3)

    t_current = Track(
        track_id=101,
        title="Current",
        artist="Artist",
        duration_seconds=200,
        genre="Rock",
    )
    t_q1 = Track(
        track_id=201,
        title="Q1",
        artist="Artist",
        duration_seconds=180,
        genre="Rock",
    )
    t_q2 = Track(
        track_id=202,
        title="Q2",
        artist="Artist",
        duration_seconds=220,
        genre="Rock",
        is_deleted=True,
    )

    user_repo = MagicMock()
    user_repo.find_by_id.return_value = user

    jam_repo = MagicMock()
    jam_repo.find_by_id.return_value = jam
    jam_repo.list_queue.return_value = [q1, q2]

    track_repo = MagicMock()
    track_repo.find_by_ids.return_value = {
        101: t_current,
        201: t_q1,
        202: t_q2,
    }

    use_case = GetJamStateUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    result = use_case.execute(jam_id=10, user_id=1)

    assert result.jam == jam
    assert result.current_track == t_current
    # q2 is deleted, so it should be omitted
    assert result.queue == [q1]

    # Batch query called once with all track IDs
    track_repo.find_by_ids.assert_called_once()
    called_ids = track_repo.find_by_ids.call_args[0][0]
    assert set(called_ids) == {101, 201, 202}
    track_repo.find_by_id.assert_not_called()


def test_get_jam_state_filters_explicit_tracks_for_minors() -> None:
    minor = User(
        user_id=2,
        email="minor@test.com",
        password_hash="pw",
        display_name="Minor",
        age=14,
        plan_id=1,
        spotify_premium=True,
    )
    jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Family Jam",
        is_active=True,
        current_track_id=101,
    )
    q1 = JamQueueItem(jam_id=10, track_id=201, initial_vote_points=5)

    t_current = Track(
        track_id=101,
        title="Explicit Current",
        artist="Artist",
        duration_seconds=200,
        genre="Rap",
        explicit=True,
    )
    t_q1 = Track(
        track_id=201,
        title="Explicit Q1",
        artist="Artist",
        duration_seconds=180,
        genre="Rap",
        explicit=True,
    )

    user_repo = MagicMock()
    user_repo.find_by_id.return_value = minor

    jam_repo = MagicMock()
    jam_repo.find_by_id.return_value = jam
    jam_repo.list_queue.return_value = [q1]

    track_repo = MagicMock()
    track_repo.find_by_ids.return_value = {
        101: t_current,
        201: t_q1,
    }

    use_case = GetJamStateUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=track_repo,
    )
    result = use_case.execute(jam_id=10, user_id=2)

    assert result.current_track is None
    assert result.queue == []


def test_get_jam_state_user_not_found() -> None:
    user_repo = MagicMock()
    user_repo.find_by_id.return_value = None

    use_case = GetJamStateUseCase(
        jam_repo=MagicMock(),
        user_repo=user_repo,
        track_repo=MagicMock(),
    )
    with pytest.raises(EntityNotFoundError):
        use_case.execute(jam_id=1, user_id=999)


def test_get_jam_state_jam_not_found() -> None:
    user_repo = MagicMock()
    user_repo.find_by_id.return_value = MagicMock()

    jam_repo = MagicMock()
    jam_repo.find_by_id.return_value = None

    use_case = GetJamStateUseCase(
        jam_repo=jam_repo,
        user_repo=user_repo,
        track_repo=MagicMock(),
    )
    with pytest.raises(EntityNotFoundError):
        use_case.execute(jam_id=999, user_id=1)


def test_get_jam_state_requires_spotify_premium() -> None:
    user_repo = MagicMock()
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@test.com",
        password_hash="pw",
        display_name="Free",
        age=22,
        plan_id=1,
        spotify_id="spot_1",
        spotify_premium=False,
    )
    use_case = GetJamStateUseCase(
        jam_repo=MagicMock(),
        user_repo=user_repo,
        track_repo=MagicMock(),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(jam_id=1, user_id=1)
    assert exc_info.value.details.get("rule_name") == "spotify_premium_required"


def test_get_jam_state_requires_spotify_connection_when_unlinked() -> None:
    user_repo = MagicMock()
    user_repo.find_by_id.return_value = User(
        user_id=1,
        email="free@test.com",
        password_hash="pw",
        display_name="Free",
        age=22,
        plan_id=1,
        spotify_id=None,
        spotify_premium=False,
    )
    use_case = GetJamStateUseCase(
        jam_repo=MagicMock(),
        user_repo=user_repo,
        track_repo=MagicMock(),
    )
    with pytest.raises(PermissionDeniedError) as exc_info:
        use_case.execute(jam_id=1, user_id=1)
    assert exc_info.value.details.get("rule_name") == "spotify_connection_required"


def _adult_user(user_id: int = 1) -> User:
    return User(
        user_id=user_id,
        email=f"u{user_id}@test.com",
        password_hash="pw",
        display_name=f"User {user_id}",
        age=22,
        plan_id=1,
        spotify_premium=True,
    )


def test_get_jam_state_auto_advance_skips_when_not_ready_or_not_elapsed() -> None:
    from datetime import UTC, datetime, timedelta

    user_repo = MagicMock()
    user_repo.find_by_id.return_value = _adult_user(1)

    jam_repo = MagicMock()
    jam_repo.list_queue.return_value = []
    jam_repo.count_skip_votes.return_value = 0

    track_repo = MagicMock()
    track_repo.find_by_ids.return_value = {}

    use_case = GetJamStateUseCase(
        jam_repo=jam_repo, user_repo=user_repo, track_repo=track_repo
    )

    # current_track_started_at is None -> no advance
    jam_no_start = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
        current_track_started_at=None,
    )
    jam_repo.find_by_id.return_value = jam_no_start
    use_case.execute(jam_id=10, user_id=1)
    jam_repo.save.assert_not_called()

    # current_track missing -> no advance
    jam_missing_track = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
        current_track_started_at=datetime.now(UTC) - timedelta(seconds=300),
    )
    jam_repo.find_by_id.return_value = jam_missing_track
    track_repo.find_by_id.return_value = None
    use_case.execute(jam_id=10, user_id=1)
    jam_repo.save.assert_not_called()

    # naive current_track_started_at, elapsed < duration -> no advance
    jam_not_elapsed = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Jam",
        is_active=True,
        current_track_id=50,
        current_track_started_at=(datetime.now(UTC) - timedelta(seconds=10)).replace(
            tzinfo=None
        ),
    )
    jam_repo.find_by_id.return_value = jam_not_elapsed
    track_repo.find_by_id.return_value = Track(
        track_id=50, title="Song", artist="A", duration_seconds=180, genre="Rock"
    )
    use_case.execute(jam_id=10, user_id=1)
    jam_repo.save.assert_not_called()


def test_get_jam_state_auto_advance_deactivates_at_max_duration_and_clears_empty_queue() -> (
    None
):
    from datetime import UTC, datetime, timedelta

    user_repo = MagicMock()
    user_repo.find_by_id.return_value = _adult_user(1)

    track_repo = MagicMock()
    track_repo.find_by_id.return_value = Track(
        track_id=50, title="Song", artist="A", duration_seconds=200, genre="Rock"
    )
    track_repo.find_by_ids.return_value = {}

    jam_repo = MagicMock()
    jam_repo.save.side_effect = lambda j: j
    jam_repo.list_queue.return_value = []
    jam_repo.count_skip_votes.return_value = 0

    use_case = GetJamStateUseCase(
        jam_repo=jam_repo, user_repo=user_repo, track_repo=track_repo
    )

    # Max duration reached -> jam deactivated
    max_jam = Jam(
        jam_id=10,
        host_user_id=1,
        room_name="Max Jam",
        is_active=True,
        current_track_id=50,
        current_track_started_at=datetime.now(UTC) - timedelta(seconds=250),
        duration_minutes=5,
        accumulated_duration_seconds=150,
    )
    jam_repo.find_by_id.return_value = max_jam
    res_max = use_case.execute(jam_id=10, user_id=1)
    assert res_max.jam.is_active is False
    assert res_max.jam.current_track_id is None
    assert res_max.jam.current_track_started_at is None
    jam_repo.clear_skip_votes.assert_called_with(10, 50)

    # Empty queue -> clears current track while keeping jam active
    empty_jam = Jam(
        jam_id=11,
        host_user_id=1,
        room_name="Empty Jam",
        is_active=True,
        current_track_id=50,
        current_track_started_at=datetime.now(UTC) - timedelta(seconds=250),
        duration_minutes=60,
        accumulated_duration_seconds=0,
    )
    jam_repo.find_by_id.return_value = empty_jam
    res_empty = use_case.execute(jam_id=11, user_id=1)
    assert res_empty.jam.is_active is True
    assert res_empty.jam.current_track_id is None
    assert res_empty.jam.current_track_started_at is None
