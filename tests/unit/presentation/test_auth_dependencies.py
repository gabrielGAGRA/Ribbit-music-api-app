"""Unit tests for user and admin authentication dependencies."""

from unittest.mock import MagicMock

import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.domain.exceptions import (
    AuthenticationRequiredError,
    PermissionDeniedError,
)
from app.domain.models import Plan, User
from app.infrastructure.security.token_service import HMACTokenService
from app.presentation.dependencies.auth import (
    _decode_token_user_id,
    get_current_user,
    get_current_user_id,
    get_optional_current_user,
    require_admin,
    require_user,
)


def _request_with_token_service() -> tuple[MagicMock, HMACTokenService]:
    request = MagicMock()
    token_service = HMACTokenService(secret_key="test-signing-key")
    request.app.state.container.token_service = token_service
    return request, token_service


def test_get_current_user_id_from_bearer_token() -> None:
    request, token_service = _request_with_token_service()
    token = token_service.create_access_token(user_id=42)

    user_id = get_current_user_id(request, authorization=f"Bearer {token}")

    assert user_id == 42


@pytest.mark.parametrize(
    "authorization",
    [None, "", "42", "Bearer", "Custom token", "Bearer token with spaces"],
)
def test_get_current_user_id_rejects_non_bearer_credentials(
    authorization: str | None,
) -> None:
    request, _ = _request_with_token_service()

    with pytest.raises(AuthenticationRequiredError):
        get_current_user_id(request, authorization=authorization)


def test_require_user_success() -> None:
    user = User(
        user_id=10,
        email="user@test.com",
        password_hash="pw",
        display_name="User",
        age=25,
        plan_id=1,
    )
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = user

    result = require_user(request=request, user_id=10)

    assert result == 10
    request.app.state.container.user_repo.find_by_id.assert_called_once_with(10)


def test_require_user_not_found_raises_error() -> None:
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = None

    with pytest.raises(AuthenticationRequiredError, match="User not found"):
        require_user(request=request, user_id=999)


def test_require_admin_success() -> None:
    admin_user = User(
        user_id=1,
        email="admin@ribbit.com",
        password_hash="pw",
        display_name="Admin",
        age=30,
        plan_id=1,
        is_admin=True,
    )
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = admin_user

    result = require_admin(request=request, admin_id=1)

    assert result == 1
    request.app.state.container.user_repo.find_by_id.assert_called_once_with(1)


def test_require_admin_user_not_found_raises_authentication_error() -> None:
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = None

    with pytest.raises(
        AuthenticationRequiredError, match="Administrator user not found"
    ):
        require_admin(request=request, admin_id=404)


def test_require_admin_non_admin_user_raises_permission_denied() -> None:
    regular_user = User(
        user_id=2,
        email="user@ribbit.com",
        password_hash="pw",
        display_name="Regular",
        age=22,
        plan_id=1,
        is_admin=False,
    )
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = regular_user

    with pytest.raises(
        PermissionDeniedError, match="Access restricted to administrators"
    ):
        require_admin(request=request, admin_id=2)


def test_require_user_and_optional_user_reject_minor_on_free_plan() -> None:
    minor = User(
        user_id=15,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Minor",
        age=15,
        plan_id=1,
    )
    free_plan = Plan(
        plan_id=1, name="Free", initial_monthly_price=0.0, initial_max_profiles=1
    )
    request, token_service = _request_with_token_service()
    request.app.state.container.user_repo.find_by_id.return_value = minor
    request.app.state.container.plan_repo.find_by_id.return_value = free_plan
    token = token_service.create_access_token(user_id=15)

    with pytest.raises(
        PermissionDeniedError, match="Minor users cannot use the Free plan"
    ):
        require_user(request=request, user_id=15)

    with pytest.raises(
        PermissionDeniedError, match="Minor users cannot use the Free plan"
    ):
        get_optional_current_user(request=request, authorization=f"Bearer {token}")


def test_require_user_allows_minor_linked_to_family_plan() -> None:
    minor_dep = User(
        user_id=16,
        email="minor-dep@ribbit.com",
        password_hash="pw",
        display_name="Minor Dep",
        age=15,
        plan_id=3,
        primary_account_id=1,
    )
    family_plan = Plan(
        plan_id=3, name="Família", initial_monthly_price=27.90, initial_max_profiles=4
    )
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = minor_dep
    request.app.state.container.plan_repo.find_by_id.return_value = family_plan

    assert require_user(request=request, user_id=16) == 16


def test_decode_token_user_id_unconfigured_container_and_bad_sub() -> None:
    with pytest.raises(RuntimeError, match="not configured"):
        _decode_token_user_id("tok", None)

    request_no_container = MagicMock()
    del request_no_container.app.state.container
    with pytest.raises(RuntimeError, match="not configured"):
        _decode_token_user_id("tok", request_no_container)

    request = MagicMock()
    token_service = MagicMock()
    request.app.state.container.token_service = token_service

    token_service.decode_access_token.return_value = {}
    with pytest.raises(AuthenticationRequiredError, match="missing subject"):
        get_current_user_id(request, authorization="Bearer tok")

    token_service.decode_access_token.return_value = {"sub": "not-an-int"}
    with pytest.raises(AuthenticationRequiredError, match="Invalid user ID"):
        get_current_user_id(request, authorization="Bearer tok")

    token_service.decode_access_token.return_value = {"sub": 0}
    with pytest.raises(AuthenticationRequiredError, match="Invalid user ID"):
        get_current_user_id(request, authorization="Bearer tok")


def test_get_current_user_id_rejects_bad_http_credentials() -> None:
    request, _ = _request_with_token_service()

    with pytest.raises(AuthenticationRequiredError):
        get_current_user_id(
            request,
            credentials=HTTPAuthorizationCredentials(scheme="Basic", credentials="abc"),
        )

    with pytest.raises(AuthenticationRequiredError):
        get_current_user_id(
            request,
            credentials=HTTPAuthorizationCredentials(
                scheme="Bearer", credentials="has space"
            ),
        )

    with pytest.raises(AuthenticationRequiredError):
        get_current_user_id(
            request,
            credentials=HTTPAuthorizationCredentials(scheme="Bearer", credentials=""),
        )


def test_require_user_allows_minor_when_plan_repo_is_none() -> None:
    minor = User(
        user_id=15,
        email="minor@ribbit.com",
        password_hash="pw",
        display_name="Minor",
        age=15,
        plan_id=1,
    )
    request = MagicMock()
    request.app.state.container.user_repo.find_by_id.return_value = minor
    request.app.state.container.plan_repo = None

    assert require_user(request=request, user_id=15) == 15


def test_get_current_user_fallback_when_state_user_missing() -> None:
    user = User(
        user_id=10,
        email="user@test.com",
        password_hash="pw",
        display_name="User",
        age=25,
        plan_id=1,
    )
    request = MagicMock()
    request.state.user = None
    request.app.state.container.user_repo.find_by_id.return_value = user

    assert get_current_user(request=request, user_id=10) is user

    request.app.state.container.user_repo.find_by_id.return_value = None
    with pytest.raises(AuthenticationRequiredError, match="User not found"):
        get_current_user(request=request, user_id=10)


def test_get_optional_current_user_anon_missing_and_valid() -> None:
    request, token_service = _request_with_token_service()
    assert get_optional_current_user(request=request) is None

    token = token_service.create_access_token(user_id=20)
    request.app.state.container.user_repo.find_by_id.return_value = None
    with pytest.raises(AuthenticationRequiredError, match="User not found"):
        get_optional_current_user(request=request, authorization=f"Bearer {token}")

    adult = User(
        user_id=20,
        email="adult@test.com",
        password_hash="pw",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    request.app.state.container.user_repo.find_by_id.return_value = adult
    assert (
        get_optional_current_user(request=request, authorization=f"Bearer {token}")
        is adult
    )
