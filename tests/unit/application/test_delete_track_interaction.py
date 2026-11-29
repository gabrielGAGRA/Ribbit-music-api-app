"""Unit tests for DeleteTrackInteractionUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.ports.repositories.interaction_repository import (
    InteractionRepositoryPort,
)
from app.application.ports.repositories.plan_repository import PlanRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.use_cases.user.delete_track_interaction import (
    DeleteTrackInteractionUseCase,
)
from app.domain.exceptions import EntityNotFoundError, PermissionDeniedError
from app.domain.models.interaction import Interaction, InteractionAction
from app.domain.models.plan import Plan
from app.domain.models.user import User


def _setup() -> tuple[
    DeleteTrackInteractionUseCase,
    MagicMock,
    MagicMock,
    MagicMock,
]:
    user_repo = MagicMock(spec=UserRepositoryPort)
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    interaction_repo = MagicMock(spec=InteractionRepositoryPort)
    use_case = DeleteTrackInteractionUseCase(
        user_repo=user_repo,
        plan_repo=plan_repo,
        interaction_repo=interaction_repo,
    )
    return use_case, user_repo, plan_repo, interaction_repo


def test_delete_track_interaction_removes_dislike_for_premium_user() -> None:
    use_case, user_repo, plan_repo, interaction_repo = _setup()
    user_repo.find_by_id.return_value = User(
        user_id=7,
        email="pro@example.com",
        password_hash="h",
        display_name="Pro",
        age=25,
        plan_id=2,
    )
    plan_repo.find_by_id.return_value = Plan(
        plan_id=2, name="Pro", initial_monthly_price=19.9
    )
    interaction_repo.find_by_user_and_track.return_value = Interaction(
        interaction_id=1,
        user_id=7,
        track_id=42,
        action=InteractionAction.DISLIKE,
    )
    interaction_repo.delete_by_user_and_track.return_value = True

    deleted = use_case.execute(user_id=7, track_id=42)

    assert deleted is True
    interaction_repo.delete_by_user_and_track.assert_called_once_with(7, 42)


def test_delete_track_interaction_requires_premium() -> None:
    use_case, user_repo, plan_repo, interaction_repo = _setup()
    user_repo.find_by_id.return_value = User(
        user_id=7,
        email="free@example.com",
        password_hash="h",
        display_name="Free",
        age=25,
        plan_id=1,
    )
    plan_repo.find_by_id.return_value = Plan(
        plan_id=1, name="Free", initial_monthly_price=0.0
    )

    with pytest.raises(PermissionDeniedError):
        use_case.execute(user_id=7, track_id=42)

    interaction_repo.delete_by_user_and_track.assert_not_called()


def test_delete_track_interaction_raises_when_missing() -> None:
    use_case, user_repo, plan_repo, interaction_repo = _setup()
    user_repo.find_by_id.return_value = User(
        user_id=7,
        email="pro@example.com",
        password_hash="h",
        display_name="Pro",
        age=25,
        plan_id=2,
    )
    plan_repo.find_by_id.return_value = Plan(
        plan_id=2, name="Pro", initial_monthly_price=19.9
    )
    interaction_repo.find_by_user_and_track.return_value = None

    with pytest.raises(EntityNotFoundError):
        use_case.execute(user_id=7, track_id=999)

    interaction_repo.delete_by_user_and_track.assert_not_called()
