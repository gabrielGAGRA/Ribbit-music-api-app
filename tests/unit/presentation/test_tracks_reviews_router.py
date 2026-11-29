"""Unit tests for tracks_reviews router functions."""

from unittest.mock import MagicMock

from app.application.dtos.review_dtos import (
    PublishReviewCommand,
    SearchTracksCommand,
    UserTrackInteractionResult,
)
from app.application.use_cases.review import (
    DeleteReviewUseCase,
    GetCommunityFeedUseCase,
    GetRecentlyInteractedTracksUseCase,
    LikeReviewCommentUseCase,
    PublishReviewUseCase,
    SaveSearchTrackLikeUseCase,
    SearchTracksUseCase,
)
from app.domain.models import (
    Interaction,
    InteractionAction,
    ReviewComment,
    Track,
)
from app.presentation.routers.tracks_reviews import (
    delete_review,
    get_community_feed,
    get_recently_interacted_tracks,
    get_track_reviews,
    like_review,
    publish_review,
    save_search_track_like,
    search_tracks,
)
from app.presentation.schemas.discovery import TrackSearchQuery
from app.presentation.schemas.tracks_reviews import (
    PublishReviewRequest,
    SaveSearchTrackLikeRequest,
)


def test_search_tracks_forwards_command_and_serializes_tracks() -> None:
    mock_use_case = MagicMock(spec=SearchTracksUseCase)
    track = Track(
        track_id=101,
        title="Ribbit Anthem",
        artist="Frog Band",
        duration_seconds=210,
        genre="indie",
        album="Pond Tunes",
        country="BR",
        release_year=2025,
        explicit=False,
    )
    mock_use_case.execute.return_value = [track]
    query = TrackSearchQuery(
        query="Ribbit",
        artist="Frog Band",
        album="Pond Tunes",
        genre="indie",
        year=2025,
        limit=15,
        offset=5,
    )

    res = search_tracks(user_id=7, query=query, use_case=mock_use_case)

    assert len(res) == 1
    assert res[0].track_id == 101
    assert res[0].title == "Ribbit Anthem"
    mock_use_case.execute.assert_called_once_with(
        SearchTracksCommand(
            user_id=7,
            query="Ribbit",
            artist="Frog Band",
            album="Pond Tunes",
            genre="indie",
            year=2025,
            limit=15,
            offset=5,
        )
    )


def test_publish_review_forwards_command_and_returns_response() -> None:
    mock_use_case = MagicMock(spec=PublishReviewUseCase)
    review = ReviewComment(
        review_id=50,
        user_id=7,
        track_id=101,
        initial_rating=4,
        text="Great bassline!",
        initial_likes_count=0,
    )
    mock_use_case.execute.return_value = review
    req = PublishReviewRequest(
        track_id=101,
        rating=4,
        text="Great bassline!",
    )

    res = publish_review(req=req, user_id=7, use_case=mock_use_case)

    assert res.review_id == 50
    assert res.user_id == 7
    assert res.track_id == 101
    assert res.rating == 4
    assert res.text == "Great bassline!"
    mock_use_case.execute.assert_called_once_with(
        PublishReviewCommand(
            user_id=7,
            track_id=101,
            rating=4,
            text="Great bassline!",
        )
    )


def test_delete_review_router_calls_use_case_and_returns_success() -> None:
    mock_use_case = MagicMock(spec=DeleteReviewUseCase)
    mock_use_case.execute.return_value = True

    res = delete_review(review_id=50, user_id=7, use_case=mock_use_case)

    assert res.success is True
    mock_use_case.execute.assert_called_once_with(review_id=50, user_id=7)


def test_get_recently_interacted_tracks_router_returns_response_list() -> None:
    mock_use_case = MagicMock(spec=GetRecentlyInteractedTracksUseCase)
    interaction = Interaction(
        interaction_id=1,
        user_id=7,
        track_id=101,
        action=InteractionAction.LIKE,
    )
    track = Track(
        track_id=101,
        title="Song",
        artist="Artist",
        duration_seconds=200,
        genre="Pop",
    )
    mock_use_case.execute.return_value = [
        UserTrackInteractionResult(interaction=interaction, track=track)
    ]

    res = get_recently_interacted_tracks(user_id=7, use_case=mock_use_case, limit=10)

    assert len(res) == 1
    assert res[0].interaction.interaction_id == 1
    assert res[0].track.track_id == 101
    mock_use_case.execute.assert_called_once_with(user_id=7, limit=10)


def test_save_search_track_like_router_calls_use_case_and_returns_success() -> None:
    mock_use_case = MagicMock(spec=SaveSearchTrackLikeUseCase)
    mock_use_case.execute.return_value = True
    req = SaveSearchTrackLikeRequest(playlist_id=12)

    res = save_search_track_like(
        track_id=101,
        user_id=7,
        req=req,
        use_case=mock_use_case,
    )

    assert res.success is True
    mock_use_case.execute.assert_called_once_with(
        user_id_or_cmd=7,
        track_id=101,
        playlist_id=12,
    )


def test_get_community_feed_accepts_custom_query_params() -> None:
    mock_use_case = MagicMock(spec=GetCommunityFeedUseCase)
    review = ReviewComment(
        review_id=1,
        user_id=7,
        track_id=101,
        initial_rating=5,
        text="Sensational track!",
        initial_likes_count=12,
        author_name="Alice",
        track_title="Song A",
        track_artist="Artist B",
        track_image="https://example.com/cover.jpg",
    )
    mock_use_case.execute.return_value = [review]

    res = get_community_feed(
        use_case=mock_use_case, days=14, limit=25, sort_by="rating_desc"
    )

    assert len(res) == 1
    assert res[0].review_id == 1
    assert res[0].author_name == "Alice"
    assert res[0].track_title == "Song A"
    assert res[0].track_artist == "Artist B"
    assert res[0].track_image == "https://example.com/cover.jpg"
    mock_use_case.execute.assert_called_once_with(
        days=14, limit=25, sort_by="rating_desc"
    )


def test_get_community_feed_defaults() -> None:
    mock_use_case = MagicMock(spec=GetCommunityFeedUseCase)
    empty_feed: list[ReviewComment] = []
    mock_use_case.execute.return_value = empty_feed

    res = get_community_feed(use_case=mock_use_case)

    assert res == []
    mock_use_case.execute.assert_called_once_with(days=None, limit=10, sort_by="likes")


def test_get_track_reviews_returns_review_list_for_active_track() -> None:
    mock_use_case = MagicMock()
    review = ReviewComment(
        review_id=50,
        user_id=7,
        track_id=101,
        initial_rating=4,
        text="Great bassline!",
        initial_likes_count=2,
    )
    mock_use_case.execute.return_value = [review]

    result = get_track_reviews(
        track_id=101,
        use_case=mock_use_case,
    )

    assert len(result) == 1
    assert result[0].review_id == 50
    mock_use_case.execute.assert_called_once_with(
        track_id=101, limit=50, sort_by="recent"
    )


def test_like_review_router_passes_review_and_user_id() -> None:
    mock_use_case = MagicMock(spec=LikeReviewCommentUseCase)
    review = ReviewComment(
        review_id=1,
        user_id=10,
        track_id=100,
        initial_rating=5,
        text="Awesome!",
        initial_likes_count=1,
    )
    mock_use_case.execute.return_value = review

    res = like_review(review_id=1, user_id=20, use_case=mock_use_case)

    assert res.review_id == 1
    assert res.likes_count == 1
    mock_use_case.execute.assert_called_once_with(review_id=1, user_id=20)


def test_search_tracks_forwards_include_deleted_query_flag() -> None:
    mock_use_case = MagicMock()
    mock_use_case.execute.return_value = [
        Track(
            track_id=102,
            title="Removed",
            artist="Band",
            duration_seconds=180,
            genre="Pop",
            is_deleted=True,
        )
    ]
    query = TrackSearchQuery(query="Removed", include_deleted=True)

    res = search_tracks(user_id=7, query=query, use_case=mock_use_case)

    assert len(res) == 1
    assert res[0].is_deleted is True
    mock_use_case.execute.assert_called_once_with(
        SearchTracksCommand(
            user_id=7,
            query="Removed",
            include_deleted=True,
            limit=20,
            offset=0,
        )
    )


def test_search_tracks_forwards_album_country_and_duration_filters() -> None:
    mock_use_case = MagicMock()
    mock_use_case.execute.return_value = []
    query = TrackSearchQuery(
        album="Discovery",
        country="FR",
        min_duration=120,
        max_duration=300,
    )

    res = search_tracks(user_id=7, query=query, use_case=mock_use_case)

    assert res == []
    mock_use_case.execute.assert_called_once_with(
        SearchTracksCommand(
            user_id=7,
            album="Discovery",
            country="FR",
            min_duration=120,
            max_duration=300,
            limit=20,
            offset=0,
        )
    )


def test_get_community_feed_hides_explicit_and_deleted_when_unauthenticated() -> None:
    from app.domain.models.review import ReviewComment
    from app.presentation.routers.tracks_reviews import get_community_feed

    clean_review = ReviewComment(
        review_id=1, user_id=2, track_id=10, initial_rating=5, text="Clean"
    )
    explicit_review = ReviewComment(
        review_id=2, user_id=2, track_id=11, initial_rating=5, text="Explicit"
    )
    deleted_review = ReviewComment(
        review_id=3, user_id=2, track_id=12, initial_rating=4, text="Deleted"
    )
    mock_use_case = MagicMock()
    mock_use_case.execute.return_value = [
        clean_review,
        explicit_review,
        deleted_review,
    ]
    mock_track_repo = MagicMock()
    mock_track_repo.find_by_ids.return_value = {
        10: Track(
            track_id=10,
            title="Clean",
            artist="A",
            duration_seconds=180,
            genre="Pop",
            explicit=False,
        ),
        11: Track(
            track_id=11,
            title="Explicit",
            artist="B",
            duration_seconds=180,
            genre="Pop",
            explicit=True,
        ),
        12: Track(
            track_id=12,
            title="Deleted",
            artist="C",
            duration_seconds=180,
            genre="Pop",
            is_deleted=True,
        ),
    }

    res = get_community_feed(
        use_case=mock_use_case,
        track_repo=mock_track_repo,
        current_user=None,
    )

    assert [r.review_id for r in res] == [1]


def test_get_track_reviews_hides_explicit_track_when_unauthenticated() -> None:
    from app.domain.models.review import ReviewComment
    from app.presentation.routers.tracks_reviews import get_track_reviews

    mock_use_case = MagicMock()
    mock_use_case.execute.return_value = [
        ReviewComment(
            review_id=2, user_id=2, track_id=11, initial_rating=5, text="Explicit"
        )
    ]
    mock_track_repo = MagicMock()
    mock_track_repo.find_by_id.return_value = Track(
        track_id=11,
        title="Explicit",
        artist="B",
        duration_seconds=180,
        genre="Pop",
        explicit=True,
    )

    res = get_track_reviews(
        track_id=11,
        use_case=mock_use_case,
        track_repo=mock_track_repo,
        current_user=None,
    )

    assert res == []


def test_get_my_reviews_adult_minor_filtering_and_missing_user_id() -> None:
    import pytest

    from app.domain.models import User
    from app.domain.models.review import ReviewComment
    from app.presentation.routers.tracks_reviews import get_my_reviews

    mock_use_case = MagicMock()
    mock_track_repo = MagicMock()

    user_no_id = User(
        user_id=None,
        email="noid@r.com",
        password_hash="pw",
        display_name="NoId",
        age=25,
        plan_id=1,
    )
    with pytest.raises(RuntimeError, match="missing its persisted ID"):
        get_my_reviews(
            current_user=user_no_id,
            use_case=mock_use_case,
            track_repo=mock_track_repo,
        )

    clean_review = ReviewComment(
        review_id=1, user_id=2, track_id=10, initial_rating=5, text="Clean"
    )
    explicit_review = ReviewComment(
        review_id=2, user_id=2, track_id=11, initial_rating=5, text="Explicit"
    )
    deleted_review = ReviewComment(
        review_id=3, user_id=2, track_id=12, initial_rating=4, text="Deleted"
    )
    mock_use_case.execute.return_value = [
        clean_review,
        explicit_review,
        deleted_review,
    ]

    adult = User(
        user_id=2,
        email="adult@r.com",
        password_hash="pw",
        display_name="Adult",
        age=25,
        plan_id=1,
    )
    adult_res = get_my_reviews(
        current_user=adult,
        use_case=mock_use_case,
        track_repo=mock_track_repo,
        limit=20,
    )
    assert [r.review_id for r in adult_res] == [1, 2, 3]
    mock_track_repo.find_by_ids.assert_not_called()

    minor = User(
        user_id=3,
        email="minor@r.com",
        password_hash="pw",
        display_name="Minor",
        age=15,
        plan_id=3,
        primary_account_id=2,
    )
    mock_track_repo.find_by_ids.return_value = {
        10: Track(
            track_id=10,
            title="Clean",
            artist="A",
            duration_seconds=180,
            genre="Pop",
            explicit=False,
        ),
        11: Track(
            track_id=11,
            title="Explicit",
            artist="B",
            duration_seconds=180,
            genre="Pop",
            explicit=True,
        ),
        12: Track(
            track_id=12,
            title="Deleted",
            artist="C",
            duration_seconds=180,
            genre="Pop",
            is_deleted=True,
        ),
    }
    minor_res = get_my_reviews(
        current_user=minor,
        use_case=mock_use_case,
        track_repo=mock_track_repo,
        limit=20,
    )
    assert [r.review_id for r in minor_res] == [1]
