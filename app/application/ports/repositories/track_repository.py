"""Persistence port for tracks."""

from typing import Protocol, runtime_checkable
lazy from collections.abc import Sequence

lazy from app.application.dtos.admin_dtos import AdminCatalogTrackResult
lazy from app.domain.models.track import Track, TrackId


@runtime_checkable
class TrackRepositoryPort(Protocol):
    def find_by_id(self, track_id: TrackId | int) -> Track | None: ...

    def find_by_ids(self, track_ids: Sequence[TrackId | int]) -> dict[int, Track]: ...

    def save(self, track: Track) -> Track: ...

    def list_active(
        self,
        *,
        limit: int,
        excluded_genres: Sequence[str] = (),
        excluded_genre_terms: Sequence[str] = (),
        preferred_genres: Sequence[str] = (),
        block_explicit: bool = False,
        excluded_ids: Sequence[int] = (),
        artist: str | Sequence[str] | None = None,
        genre: str | Sequence[str] | None = None,
        country: str | Sequence[str] | None = None,
        year: int | Sequence[int] | None = None,
        max_duration_seconds: int | None = None,
    ) -> list[Track]:
        """Returns non-deleted tracks eligible for discovery or deck curation."""
        ...

    def find_by_filters(
        self,
        *,
        artist: str | Sequence[str] | None = None,
        album: str | Sequence[str] | None = None,
        genre: str | Sequence[str] | None = None,
        country: str | Sequence[str] | None = None,
        year: int | Sequence[int] | None = None,
        min_duration_seconds: int | None = None,
        max_duration_seconds: int | None = None,
        query: str | None = None,
        min_rating: float | None = None,
        sort_by: str | None = None,
        include_deleted: bool = False,
        block_explicit: bool = False,
        excluded_genre_terms: Sequence[str] = (),
        limit: int = 50,
        offset: int = 0,
    ) -> list[Track]: ...

    def count_all(self) -> int: ...

    def count_active(self) -> int: ...

    def find_by_spotify_id(self, spotify_id: str) -> Track | None: ...

    def find_by_title_and_artist(self, title: str, artist: str) -> Track | None: ...

    def list_blocked(self) -> list[Track]: ...

    def list_blocked_with_metrics(self) -> list[AdminCatalogTrackResult]: ...

    def list_admin_catalog(
        self,
        *,
        query: str | None = None,
        include_deleted: bool = False,
        min_dislikes: int | None = None,
        sort_by: str = "id_asc",
        limit: int = 100,
        offset: int = 0,
    ) -> list[AdminCatalogTrackResult]: ...
