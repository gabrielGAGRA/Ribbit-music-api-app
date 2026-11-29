"""Unit tests for UploadPlaylistCoverUseCase and GetPlaylistCoverUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.ports.repositories.playlist_repository import (
    PlaylistRepositoryPort,
)
from app.application.use_cases.playlist.get_playlist_cover import (
    GetPlaylistCoverUseCase,
)
from app.application.use_cases.playlist.upload_playlist_cover import (
    UploadPlaylistCoverUseCase,
)
from app.domain.exceptions import EntityNotFoundError, PermissionDeniedError
from app.domain.models.playlist import Playlist


def test_upload_playlist_cover_missing_playlist_raises_not_found() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = None
    use_case = UploadPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(EntityNotFoundError):
        use_case.execute(1, 10, "image/png", b"png-bytes", "/covers/1")

    repo.save_cover_image.assert_not_called()


def test_upload_playlist_cover_non_owner_raises_permission_denied() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = Playlist(playlist_id=1, user_id=99, name="Mix")
    use_case = UploadPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(PermissionDeniedError):
        use_case.execute(1, 10, "image/png", b"png-bytes", "/covers/1")

    repo.save_cover_image.assert_not_called()


def test_upload_playlist_cover_save_returns_false_raises_not_found() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = Playlist(playlist_id=1, user_id=10, name="Mix")
    repo.save_cover_image.return_value = False
    use_case = UploadPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(EntityNotFoundError):
        use_case.execute(1, 10, "image/png", b"png-bytes", "/covers/1")


def test_upload_playlist_cover_second_find_returns_none_raises_not_found() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.side_effect = [
        Playlist(playlist_id=1, user_id=10, name="Mix"),
        None,
    ]
    repo.save_cover_image.return_value = True
    use_case = UploadPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(EntityNotFoundError):
        use_case.execute(1, 10, "image/png", b"png-bytes", "/covers/1")


def test_upload_playlist_cover_happy_path() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    initial = Playlist(playlist_id=1, user_id=10, name="Mix")
    updated = Playlist(
        playlist_id=1, user_id=10, name="Mix", cover_image_url="/covers/1"
    )
    repo.find_by_id.side_effect = [initial, updated]
    repo.save_cover_image.return_value = True
    use_case = UploadPlaylistCoverUseCase(playlist_repo=repo)

    result = use_case.execute(1, 10, "image/jpeg", b"jpeg-bytes", "/covers/1")

    assert result is updated
    repo.save_cover_image.assert_called_once_with(
        playlist_id=1,
        content_type="image/jpeg",
        image_data=b"jpeg-bytes",
        cover_image_url="/covers/1",
    )


def test_get_playlist_cover_missing_playlist_raises_not_found() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = None
    use_case = GetPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(EntityNotFoundError):
        use_case.execute(1, 10)

    repo.get_cover_image.assert_not_called()


def test_get_playlist_cover_non_owner_raises_permission_denied() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = Playlist(playlist_id=1, user_id=99, name="Mix")
    use_case = GetPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(PermissionDeniedError):
        use_case.execute(1, 10)

    repo.get_cover_image.assert_not_called()


def test_get_playlist_cover_missing_image_raises_not_found() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = Playlist(playlist_id=1, user_id=10, name="Mix")
    repo.get_cover_image.return_value = None
    use_case = GetPlaylistCoverUseCase(playlist_repo=repo)

    with pytest.raises(EntityNotFoundError, match="cover image not found"):
        use_case.execute(1, 10)


def test_get_playlist_cover_happy_path() -> None:
    repo = MagicMock(spec=PlaylistRepositoryPort)
    repo.find_by_id.return_value = Playlist(playlist_id=1, user_id=10, name="Mix")
    repo.get_cover_image.return_value = ("image/png", b"png-data")
    use_case = GetPlaylistCoverUseCase(playlist_repo=repo)

    content_type, data = use_case.execute(1, 10)

    assert content_type == "image/png"
    assert data == b"png-data"
