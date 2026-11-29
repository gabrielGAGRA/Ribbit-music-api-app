"""Unit tests for UpdateAdminRoleUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos.admin_dtos import UpdateAdminRoleCommand
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.use_cases.admin.update_admin_role import (
    UpdateAdminRoleUseCase,
)
from app.domain.exceptions import BusinessRuleViolationError, EntityNotFoundError
from app.domain.models import User


def test_update_admin_role_prevents_self_demotion() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    use_case = UpdateAdminRoleUseCase(user_repo=user_repo)

    with pytest.raises(
        BusinessRuleViolationError, match="Administrator cannot revoke own access"
    ):
        use_case.execute(admin_id=1, target_user_id=1, is_admin=False)

    user_repo.find_by_id.assert_not_called()
    user_repo.save.assert_not_called()


def test_update_admin_role_promotes_another_user() -> None:
    target = User(
        user_id=2,
        email="moderator@ribbit.com",
        password_hash="pw",
        display_name="Mod",
        age=28,
        plan_id=1,
        is_admin=False,
    )

    def _save_user(u: User) -> User:
        return u

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = target
    user_repo.save.side_effect = _save_user
    audit_log_repo = MagicMock()

    use_case = UpdateAdminRoleUseCase(
        user_repo=user_repo,
        audit_log_repo=audit_log_repo,
    )
    result = use_case.execute(admin_id=1, target_user_id=2, is_admin=True)

    assert result.is_admin is True
    user_repo.save.assert_called_once_with(target)
    audit_log_repo.log_event.assert_called_once_with(
        "ADMIN_ROLE_UPDATED:moderator@ribbit.com:True", "OK"
    )


def test_update_admin_role_user_not_found_raises_entity_not_found() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = None

    use_case = UpdateAdminRoleUseCase(user_repo=user_repo)

    with pytest.raises(EntityNotFoundError, match="User with ID 99 not found"):
        use_case.execute(admin_id=1, target_user_id=99, is_admin=False)


def test_update_admin_role_promotes_any_registered_user() -> None:
    target = User(
        user_id=2,
        email="any.user@example.com",
        password_hash="pw",
        display_name="Any User",
        age=28,
        plan_id=1,
        is_admin=False,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = target
    user_repo.save.side_effect = lambda u: u

    use_case = UpdateAdminRoleUseCase(user_repo=user_repo)
    result = use_case.execute(admin_id=1, target_user_id=2, is_admin=True)

    assert result.is_admin is True
    user_repo.save.assert_called_once_with(target)


def test_update_admin_role_demotes_another_admin() -> None:
    target = User(
        user_id=2,
        email="other.admin@example.com",
        password_hash="pw",
        display_name="Other Admin",
        age=30,
        plan_id=1,
        is_admin=True,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = target
    user_repo.save.side_effect = lambda u: u
    audit_log_repo = MagicMock()

    use_case = UpdateAdminRoleUseCase(
        user_repo=user_repo,
        audit_log_repo=audit_log_repo,
    )
    result = use_case.execute(admin_id=1, target_user_id=2, is_admin=False)

    assert result.is_admin is False
    user_repo.save.assert_called_once_with(target)
    audit_log_repo.log_event.assert_called_once_with(
        "ADMIN_ROLE_UPDATED:other.admin@example.com:False", "OK"
    )


def test_update_admin_role_blocks_promoting_minor() -> None:
    minor_target = User(
        user_id=2,
        email="minor@example.com",
        password_hash="pw",
        display_name="Minor",
        age=16,
        plan_id=3,
        primary_account_id=1,
        is_admin=False,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = minor_target

    use_case = UpdateAdminRoleUseCase(user_repo=user_repo)

    with pytest.raises(
        BusinessRuleViolationError, match="Minor accounts cannot be promoted"
    ):
        use_case.execute(admin_id=1, target_user_id=2, is_admin=True)

    user_repo.save.assert_not_called()


def test_update_admin_role_command_and_missing_arg_value_error() -> None:
    target = User(
        user_id=2,
        email="user@example.com",
        password_hash="pw",
        display_name="User",
        age=25,
        plan_id=1,
        is_admin=False,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = target
    user_repo.save.side_effect = lambda u: u

    use_case = UpdateAdminRoleUseCase(user_repo=user_repo)

    with pytest.raises(
        ValueError, match="admin_id, target_user_id, and is_admin are required"
    ):
        use_case.execute(admin_id=1, target_user_id=2)

    result = use_case.execute(
        UpdateAdminRoleCommand(admin_id=1, target_user_id=2, is_admin=True)
    )
    assert result.is_admin is True
