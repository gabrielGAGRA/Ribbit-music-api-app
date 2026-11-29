"""Unit tests for SpotifyHostQueueAdapter."""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

from app.domain.exceptions import ExternalServiceError, PermissionDeniedError
from app.domain.models.user import User
from app.infrastructure.adapters.spotify.credentials import SpotifyCredentials
from app.infrastructure.adapters.spotify.host_queue import SpotifyHostQueueAdapter


def _make_response(status_code: int, json_body: dict | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = {}
    resp.content = b"{}" if json_body is not None else b""
    resp.json.return_value = json_body
    return resp


def _make_owner(
    *,
    access_token: str | None = "acc_valid",
    refresh_token: str | None = "ref_tok",
    expires_delta: timedelta = timedelta(minutes=30),
) -> User:
    return User(
        user_id=1,
        email="owner@example.com",
        password_hash="pw",
        display_name="Owner",
        plan_id=1,
        spotify_id="sp_owner",
        spotify_premium=True,
        spotify_access_token=access_token,
        spotify_refresh_token=refresh_token,
        spotify_token_expires_at=datetime.now(UTC) + expires_delta,
    )


def test_enqueue_track_uses_seeded_token_and_calls_queue_endpoint() -> None:
    session = MagicMock()
    session.request.return_value = _make_response(204)
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:8888/callback",
        ),
        session=session,
    )

    adapter.enqueue_track(_make_owner(), "spotify:track:abc123")

    session.request.assert_called_once()
    call_args, call_kwargs = session.request.call_args
    assert call_args == ("POST", "https://api.spotify.com/v1/me/player/queue")
    assert call_kwargs["params"] == {"uri": "spotify:track:abc123"}
    assert call_kwargs["headers"]["Authorization"] == "Bearer acc_valid"


def test_skip_to_next_and_start_track_call_player_endpoints() -> None:
    session = MagicMock()
    session.request.return_value = _make_response(204)
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:8888/callback",
        ),
        session=session,
    )
    owner = _make_owner()

    adapter.skip_to_next(owner)
    adapter.start_track(owner, "spotify:track:xyz789")

    assert session.request.call_count == 2
    first_args, _ = session.request.call_args_list[0]
    second_args, second_kwargs = session.request.call_args_list[1]
    assert first_args == ("POST", "https://api.spotify.com/v1/me/player/next")
    assert second_args == ("PUT", "https://api.spotify.com/v1/me/player/play")
    assert second_kwargs["json"] == {"uris": ["spotify:track:xyz789"]}


def test_expired_token_refreshes_and_403_premium_required_propagates() -> None:
    session = MagicMock()
    session.request.side_effect = [
        _make_response(
            200,
            {
                "access_token": "acc_refreshed",
                "expires_in": 3600,
                "token_type": "Bearer",
            },
        ),
        _make_response(
            403,
            {
                "error": {
                    "status": 403,
                    "message": "Player command failed: Premium required",
                    "reason": "PREMIUM_REQUIRED",
                }
            },
        ),
    ]
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:8888/callback",
        ),
        session=session,
    )
    owner = _make_owner(access_token="expired", expires_delta=timedelta(minutes=-5))

    with pytest.raises(PermissionDeniedError) as exc_info:
        adapter.enqueue_track(owner, "spotify:track:abc123")
    assert exc_info.value.details.get("rule_name") == "spotify_premium_required"

    assert session.request.call_args_list[0][0] == (
        "POST",
        "https://accounts.spotify.com/api/token",
    )
    assert session.request.call_args_list[1][1]["headers"]["Authorization"] == (
        "Bearer acc_refreshed"
    )


def test_container_wires_spotify_host_queue_when_client_id_configured(
    tmp_path,
) -> None:
    from app.composition.container import build_container
    from app.config import Settings

    db_file = tmp_path / "test_jam_wiring.db"
    settings = Settings(
        db_path=str(db_file),
        jwt_secret="test-secret-with-at-least-32-characters-1234",
        spotify_client_id="cid-123",
        spotify_client_secret="csec-456",
        spotify_redirect_uri="http://127.0.0.1:4200/callback",
    )
    container = build_container(settings)
    try:
        assert isinstance(
            container.vote_jam_track_use_case.spotify_queue,
            SpotifyHostQueueAdapter,
        )
        assert isinstance(
            container.vote_skip_jam_track_use_case.spotify_queue,
            SpotifyHostQueueAdapter,
        )
        assert isinstance(
            container.advance_jam_playback_use_case.spotify_queue,
            SpotifyHostQueueAdapter,
        )
        assert (
            container.advance_jam_playback_use_case.user_repo
            is container.vote_jam_track_use_case.user_repo
        )
    finally:
        container.connection.close()
        container.http_session.close()


def test_enqueue_track_falls_back_to_available_device_on_404() -> None:
    session = MagicMock()
    session.request.side_effect = [
        _make_response(404, {"error": {"status": 404, "message": "No active device"}}),
        _make_response(
            200,
            {
                "devices": [
                    {
                        "id": "dev-pc-1",
                        "is_active": False,
                        "is_restricted": False,
                        "type": "Computer",
                    }
                ]
            },
        ),
        _make_response(204, None),
    ]
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:4200/callback",
        ),
        session=session,
    )
    owner = _make_owner(access_token="valid_tok", expires_delta=timedelta(minutes=30))

    adapter.enqueue_track(owner, "spotify:track:0fFKc3ExiRc2oztY0CiLbT")

    assert session.request.call_count == 3
    assert session.request.call_args_list[1][0] == (
        "GET",
        "https://api.spotify.com/v1/me/player/devices",
    )
    assert session.request.call_args_list[2][0] == (
        "POST",
        "https://api.spotify.com/v1/me/player/queue",
    )
    assert session.request.call_args_list[2][1]["params"] == {
        "uri": "spotify:track:0fFKc3ExiRc2oztY0CiLbT",
        "device_id": "dev-pc-1",
    }


def test_build_client_handles_refresh_only_and_none_expiry_and_build_player() -> None:
    from app.infrastructure.adapters.spotify.player import SpotifyPlayer

    session = MagicMock()
    session.request.side_effect = [
        _make_response(
            200,
            {
                "access_token": "acc_from_refresh",
                "expires_in": 3600,
                "token_type": "Bearer",
            },
        ),
        _make_response(204),
        _make_response(204),
    ]
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:4200/callback",
        ),
        session=session,
    )

    refresh_only = _make_owner(access_token=None, refresh_token="ref_only")
    adapter.skip_to_next(refresh_only)
    assert session.request.call_args_list[0][0] == (
        "POST",
        "https://accounts.spotify.com/api/token",
    )
    assert (
        session.request.call_args_list[1][1]["headers"]["Authorization"]
        == "Bearer acc_from_refresh"
    )

    no_expiry_owner = _make_owner(access_token="acc_no_exp", refresh_token="ref_tok")
    no_expiry_owner.spotify_token_expires_at = None
    adapter.skip_to_next(no_expiry_owner)
    assert (
        session.request.call_args_list[2][1]["headers"]["Authorization"]
        == "Bearer acc_no_exp"
    )

    naive_expiry_owner = _make_owner(access_token="acc_naive", refresh_token="ref_tok")
    naive_expiry_owner.spotify_token_expires_at = datetime.now(UTC).replace(
        tzinfo=None
    ) + timedelta(minutes=10)
    player = adapter._build_player(naive_expiry_owner)
    assert isinstance(player, SpotifyPlayer)


def test_pick_fallback_device_id_covers_invalid_restricted_active_and_non_computer() -> (
    None
):
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:4200/callback",
        ),
        session=MagicMock(),
    )
    http = MagicMock()

    http.request.return_value = ["not-a-dict"]
    assert adapter._pick_fallback_device_id(http) is None

    http.request.return_value = {"devices": "not-a-list"}
    assert adapter._pick_fallback_device_id(http) is None

    http.request.return_value = {
        "devices": [
            "bad-item",
            {"id": "", "is_restricted": False},
            {"id": "dev-restricted", "is_restricted": True, "is_active": True},
        ]
    }
    assert adapter._pick_fallback_device_id(http) is None

    http.request.return_value = {
        "devices": [
            {
                "id": "dev-pc",
                "is_active": False,
                "is_restricted": False,
                "type": "Computer",
            },
            {
                "id": "dev-active-speaker",
                "is_active": True,
                "is_restricted": False,
                "type": "Speaker",
            },
        ]
    }
    assert adapter._pick_fallback_device_id(http) == "dev-active-speaker"

    http.request.return_value = {
        "devices": [
            {
                "id": "dev-phone",
                "is_active": False,
                "is_restricted": False,
                "type": "Smartphone",
            },
            {
                "id": "dev-tv",
                "is_active": False,
                "is_restricted": False,
                "type": "TV",
            },
        ]
    }
    assert adapter._pick_fallback_device_id(http) == "dev-phone"


def test_run_with_device_fallback_reraises_non_404_and_404_without_device() -> None:
    session = MagicMock()
    adapter = SpotifyHostQueueAdapter(
        credentials=SpotifyCredentials(
            client_id="cid",
            client_secret="csec",
            redirect_uri="http://127.0.0.1:4200/callback",
        ),
        session=session,
    )
    owner = _make_owner(access_token="valid_tok", expires_delta=timedelta(minutes=30))

    session.request.return_value = _make_response(
        500, {"error": {"status": 500, "message": "Server error"}}
    )
    with pytest.raises(ExternalServiceError) as exc_500:
        adapter.skip_to_next(owner)
    assert exc_500.value.details.get("status_code") == 500
    assert session.request.call_count == 1

    session.request.reset_mock()
    session.request.side_effect = [
        _make_response(404, {"error": {"status": 404, "message": "No active device"}}),
        _make_response(200, {"devices": []}),
    ]
    with pytest.raises(ExternalServiceError) as exc_404:
        adapter.skip_to_next(owner)
    assert exc_404.value.details.get("status_code") == 404
    assert session.request.call_count == 2
