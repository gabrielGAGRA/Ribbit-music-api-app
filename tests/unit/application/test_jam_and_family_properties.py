"""Property-based tests for Jam skip quorum/duration and Family birth_date rules."""

from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.application.dtos.jam_dtos import VoteSkipJamTrackCommand
from app.application.use_cases.jam.vote_skip_jam_track import VoteSkipJamTrackUseCase
from app.application.use_cases.user.add_family_member import AddFamilyMemberUseCase
from app.domain.exceptions import BusinessRuleViolationError
from app.domain.models.jam import Jam, JamQueueItem
from app.domain.models.plan import Plan
from app.domain.models.track import Track
from app.domain.models.user import User


class _FakeJamRepo:
    def __init__(self, jam: Jam) -> None:
        self.jam = jam
        self.skip_votes: dict[tuple[int, int], set[int]] = {}
        self.queue: list[JamQueueItem] = []

    def find_by_id(self, jam_id: int) -> Jam | None:
        return self.jam if self.jam.jam_id == jam_id else None

    def save(self, jam: Jam) -> Jam:
        self.jam = jam
        return jam

    def list_queue(self, jam_id: int) -> list[JamQueueItem]:
        return list(self.queue)

    def remove_track_from_queue(self, jam_id: int, track_id: int) -> bool:
        self.queue = [item for item in self.queue if item.track_id != track_id]
        return True

    def record_skip_vote(self, jam_id: int, track_id: int, user_id: int) -> bool:
        voters = self.skip_votes.setdefault((jam_id, track_id), set())
        voters.add(user_id)
        return True

    def count_skip_votes(self, jam_id: int, track_id: int) -> int:
        return len(self.skip_votes.get((jam_id, track_id), set()))

    def clear_skip_votes(self, jam_id: int, track_id: int | None = None) -> None:
        if track_id is None:
            self.skip_votes.clear()
        else:
            self.skip_votes.pop((jam_id, track_id), None)


class _FakeJamUserRepo:
    def __init__(self, users: dict[int, User]) -> None:
        self.users = users

    def find_by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)


class _FakeTrackRepo:
    def __init__(self, tracks: dict[int, Track]) -> None:
        self.tracks = tracks

    def find_by_id(self, track_id: int) -> Track | None:
        return self.tracks.get(track_id)


class _FakeFamilyUserRepo:
    def __init__(self, primary_user: User) -> None:
        self.users_by_id: dict[int, User] = {primary_user.user_id or 1: primary_user}
        self.users_by_email: dict[str, User] = {primary_user.email: primary_user}
        self._next_id = 100

    def find_by_id(self, user_id: int) -> User | None:
        return self.users_by_id.get(user_id)

    def find_by_email(self, email: str) -> User | None:
        return self.users_by_email.get(email.strip().lower())

    def list_dependents(self, primary_user_id: int) -> list[User]:
        return [
            u
            for u in self.users_by_id.values()
            if u.primary_account_id == primary_user_id
        ]

    def save(self, user: User) -> User:
        if user.user_id is None:
            user.user_id = self._next_id
            self._next_id += 1
        self.users_by_id[user.user_id] = user
        self.users_by_email[user.email] = user
        return user


class _FakePlanRepo:
    def __init__(self, plan: Plan) -> None:
        self.plan = plan

    def find_by_id(self, plan_id: int) -> Plan | None:
        return self.plan if self.plan.plan_id == plan_id else None

    def list_all(self) -> list[Plan]:
        return [self.plan]


class _FakePasswordHasher:
    def hash_password(self, password: str) -> str:
        return f"hashed:{password}"

    def verify_password(self, password: str, password_hash: str) -> bool:
        return password_hash == f"hashed:{password}"


@given(
    votes_count=st.integers(min_value=1, max_value=6),
    threshold=st.integers(min_value=1, max_value=6),
    duration_minutes=st.integers(min_value=1, max_value=10),
    track_duration=st.integers(min_value=10, max_value=700),
    initial_accumulated=st.integers(min_value=0, max_value=600),
)
@example(
    votes_count=3,
    threshold=3,
    duration_minutes=5,
    track_duration=200,
    initial_accumulated=100,
)
@example(
    votes_count=2,
    threshold=3,
    duration_minutes=5,
    track_duration=200,
    initial_accumulated=100,
)
@settings(max_examples=50, deadline=None)
def test_vote_skip_quorum_and_duration_termination(
    votes_count: int,
    threshold: int,
    duration_minutes: int,
    track_duration: int,
    initial_accumulated: int,
) -> None:
    jam = Jam(
        jam_id=1,
        host_user_id=1,
        room_name="Property Jam",
        duration_minutes=duration_minutes,
        skip_votes_threshold=threshold,
        accumulated_duration_seconds=initial_accumulated,
        current_track_id=10,
    )
    track = Track(
        track_id=10,
        title="Active Track",
        artist="Artist",
        duration_seconds=track_duration,
        genre="Rock",
    )
    users = {
        uid: User(
            user_id=uid,
            email=f"u{uid}@example.com",
            password_hash="pw",
            display_name=f"User {uid}",
            age=25,
            plan_id=1,
            spotify_premium=True,
        )
        for uid in range(1, votes_count + 1)
    }

    use_case = VoteSkipJamTrackUseCase(
        jam_repo=_FakeJamRepo(jam),  # type: ignore[arg-type]
        user_repo=_FakeJamUserRepo(users),  # type: ignore[arg-type]
        track_repo=_FakeTrackRepo({10: track}),  # type: ignore[arg-type]
    )

    result = None
    for uid in range(1, votes_count + 1):
        result = use_case.execute(
            VoteSkipJamTrackCommand(jam_id=1, user_id=uid, track_id=10)
        )
        if result.advanced:
            assert uid == threshold
            break

    assert result is not None
    expected_advanced = votes_count >= threshold
    assert result.advanced is expected_advanced
    assert result.threshold == threshold
    if expected_advanced:
        assert result.votes == threshold
        expected_active = initial_accumulated + track_duration < duration_minutes * 60
        assert jam.is_active is expected_active
        assert result.is_active is expected_active
    else:
        assert result.votes == votes_count
        assert jam.is_active is True
        assert jam.accumulated_duration_seconds == initial_accumulated


def _build_family_use_case() -> AddFamilyMemberUseCase:
    primary = User(
        user_id=1,
        email="primary@example.com",
        password_hash="hashed:secret",
        display_name="Primary",
        age=35,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    return AddFamilyMemberUseCase(
        user_repo=_FakeFamilyUserRepo(primary),  # type: ignore[arg-type]
        plan_repo=_FakePlanRepo(family_plan),  # type: ignore[arg-type]
        password_hasher=_FakePasswordHasher(),  # type: ignore[arg-type]
    )


def _today() -> date:
    return datetime.now(tz=UTC).date()


def _exact_18_birthday(today: date) -> date:
    try:
        return today.replace(year=today.year - 18)
    except ValueError:
        return date(today.year - 18, 2, 28)


@given(
    birth_date=st.dates(
        min_value=date(1920, 1, 1),
        max_value=_today(),
    )
)
@example(birth_date=date(2000, 2, 29))
@example(birth_date=_exact_18_birthday(_today()))
@settings(max_examples=50, deadline=None)
def test_add_family_member_birth_date_age_and_minor_invariant(
    birth_date: date,
) -> None:
    use_case = _build_family_use_case()
    today = _today()
    dependent = use_case.execute(
        primary_user_id=1,
        email="dependent@example.com",
        password="secret",
        display_name="Dependent",
        birth_date=birth_date.isoformat(),
    )

    assert dependent.age == dependent.current_age(today)
    assert dependent.is_minor() is (dependent.age < 18)


def test_add_family_member_exact_18th_birthday_boundary() -> None:
    today = _today()
    exact_18 = _exact_18_birthday(today)
    day_before_18 = exact_18 + timedelta(days=1)

    adult_dep = _build_family_use_case().execute(
        primary_user_id=1,
        email="adult18@example.com",
        password="secret",
        display_name="Adult 18",
        birth_date=exact_18.isoformat(),
    )
    assert adult_dep.age == 18
    assert adult_dep.is_minor() is False

    minor_dep = _build_family_use_case().execute(
        primary_user_id=1,
        email="minor17@example.com",
        password="secret",
        display_name="Minor 17",
        birth_date=day_before_18.isoformat(),
    )
    assert minor_dep.age == 17
    assert minor_dep.is_minor() is True


@given(
    days_in_future=st.integers(min_value=1, max_value=3650),
)
@example(days_in_future=1)
@settings(max_examples=50, deadline=None)
def test_add_family_member_future_birth_date_rejected(days_in_future: int) -> None:
    future_date = _today() + timedelta(days=days_in_future)
    use_case = _build_family_use_case()
    with pytest.raises(BusinessRuleViolationError):
        use_case.execute(
            primary_user_id=1,
            email="future@example.com",
            password="secret",
            display_name="Future",
            birth_date=future_date.isoformat(),
        )


@given(
    bad_date=st.text(min_size=1, max_size=30).filter(
        lambda s: not _is_iso_date(s.strip())
    )
)
@example(bad_date="not-a-date")
@example(bad_date="2000-02-30")
@settings(max_examples=50, deadline=None)
def test_add_family_member_unparseable_birth_date_rejected(bad_date: str) -> None:
    use_case = _build_family_use_case()
    with pytest.raises(BusinessRuleViolationError):
        use_case.execute(
            primary_user_id=1,
            email="invalid@example.com",
            password="secret",
            display_name="Invalid",
            birth_date=bad_date,
        )


def _is_iso_date(value: str) -> bool:
    if not value:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True
