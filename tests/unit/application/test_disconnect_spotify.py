"""Unit tests for DisconnectSpotifyAccountUseCase."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.use_cases.spotify.disconnect_spotify import (
    DisconnectSpotifyAccountUseCase,
)
from app.domain.exceptions import EntityNotFoundError
from app.domain.models.user import User


def test_disconnect_spotify_missing_user_raises_entity_not_found() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = None

    use_case = DisconnectSpotifyAccountUseCase(user_repo=user_repo)

    with pytest.raises(EntityNotFoundError, match="User with ID 42 not found"):
        use_case.execute(42)

    user_repo.save.assert_not_called()


def test_disconnect_spotify_unlinks_and_saves_user() -> None:
    user = User(
        user_id=7,
        email="listener@ribbit.com",
        password_hash="pw",
        display_name="Listener",
        plan_id=1,
        spotify_id="sp_user_7",
        spotify_premium=True,
        spotify_access_token="acc_tok",
        spotify_refresh_token="ref_tok",
        spotify_token_expires_at=datetime.now(UTC),
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = user
    user_repo.save.side_effect = lambda u: u

    use_case = DisconnectSpotifyAccountUseCase(user_repo=user_repo)
    result = use_case.execute(7)

    assert result is user
    assert user.spotify_id is None
    assert user.spotify_premium is False
    assert user.spotify_access_token is None
    assert user.spotify_refresh_token is None
    assert user.spotify_token_expires_at is None
    user_repo.save.assert_called_once_with(user)
