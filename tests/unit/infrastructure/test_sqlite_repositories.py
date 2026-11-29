"""Unit tests for SQLite repositories implementing domain/application ports."""

import sqlite3
from datetime import UTC, datetime, timedelta
lazy from collections.abc import Iterator

import pytest

from app.domain.exceptions import EntityNotFoundError
from app.domain.models import (
    Interaction,
    InteractionAction,
    Jam,
    JamQueueItem,
    Plan,
    Playlist,
    ReviewComment,
    Track,
    User,
)
from app.infrastructure.repositories import (
    SCHEMA_PATH,
    SQLiteAuditLogRepository,
    SQLiteInteractionRepository,
    SQLiteJamRepository,
    SQLitePlanRepository,
    SQLitePlaylistRepository,
    SQLiteReviewRepository,
    SQLiteTrackRepository,
    SQLiteUserRepository,
)


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    connection.commit()
    yield connection
    connection.close()


def test_user_and_plan_repositories(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)

    plan = Plan(name="Family", initial_monthly_price=29.90, initial_max_profiles=6)
    saved_plan = plan_repo.save(plan)
    assert saved_plan.plan_id is not None
    assert plan_repo.find_by_id(saved_plan.plan_id) is not None
    assert plan_repo.find_by_name("Family") is not None

    user = User(
        email="john@example.com",
        password_hash="hashed_pw",
        display_name="John Doe",
        age=25,
        plan_id=saved_plan.plan_id,
        blocked_genres=frozenset({"metal"}),
    )
    saved_user = user_repo.save(user)
    assert saved_user.user_id is not None
    assert saved_user.blocked_genres == frozenset({"metal"})

    found_user = user_repo.find_by_email("JOHN@example.com")
    assert found_user is not None
    assert found_user.user_id == saved_user.user_id

    dependent = User(
        email="dep@example.com",
        password_hash="hashed_pw",
        display_name="Dep Doe",
        age=12,
        plan_id=saved_plan.plan_id,
        primary_account_id=saved_user.user_id,
    )
    saved_dep = user_repo.save(dependent)
    assert saved_dep.user_id is not None

    dependents = user_repo.list_dependents(saved_user.user_id)
    assert len(dependents) == 1
    assert dependents[0].email == "dep@example.com"

    assert len(user_repo.list_all()) == 2
    assert user_repo.delete(saved_dep.user_id) is True
    assert user_repo.find_by_id(saved_dep.user_id) is None


def test_track_and_interaction_repositories(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    interaction_repo = SQLiteInteractionRepository(conn)

    plan = plan_repo.save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    user = user_repo.save(
        User(
            email="jane@example.com",
            password_hash="pw",
            display_name="Jane",
            age=20,
            plan_id=plan.plan_id,
        )
    )

    t1 = track_repo.save(
        Track(
            title="Bohemian Rhapsody",
            artist="Queen",
            duration_seconds=354,
            genre="Rock",
            explicit=False,
        )
    )
    _ = track_repo.save(
        Track(
            title="Rap God",
            artist="Eminem",
            duration_seconds=363,
            genre="Hip Hop",
            explicit=True,
        )
    )

    assert track_repo.count_all() == 2
    active_clean = track_repo.list_active(limit=10, block_explicit=True)
    assert len(active_clean) == 1
    assert active_clean[0].track_id == t1.track_id

    filtered = track_repo.find_by_filters(artist="queen")
    assert len(filtered) == 1
    assert filtered[0].title == "Bohemian Rhapsody"

    interaction = Interaction(
        user_id=user.user_id,
        track_id=t1.track_id,
        action=InteractionAction.LIKE,
    )
    saved_interaction = interaction_repo.save(interaction)
    assert saved_interaction.is_positive is True

    interacted_ids = interaction_repo.list_interacted_track_ids(user.user_id)
    assert interacted_ids == [t1.track_id]

    by_user = interaction_repo.list_by_user(user.user_id, action=InteractionAction.LIKE)
    assert len(by_user) == 1


def test_list_active_filters_minor_genres(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)
    tracks = [
        ("Rap Song", "Hip-Hop/Rap"),
        ("Hip Hop Song", "Hip Hop"),
        ("Rock Song", "Rock"),
        ("Trap Song", "Brazilian Trap"),
        ("Pop Song", "Pop"),
    ]
    for title, genre in tracks:
        track_repo.save(
            Track(
                title=title,
                artist="Artist",
                duration_seconds=180,
                genre=genre,
            )
        )

    eligible = track_repo.list_active(
        limit=10,
        excluded_genre_terms=("hip hop", "rap", "trap"),
    )

    assert [track.genre for track in eligible] == ["Rock", "Pop"]


def test_interaction_repository_undoes_latest_discovery_only(
    conn: sqlite3.Connection,
) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    interaction_repo = SQLiteInteractionRepository(conn)
    plan = plan_repo.save(Plan(name="Undo", initial_monthly_price=0.0))
    user = user_repo.save(
        User(
            email="undo@example.com",
            password_hash="pw",
            display_name="Undo",
            age=20,
            plan_id=plan.plan_id,
        )
    )
    tracks = [
        track_repo.save(
            Track(
                title=f"Track {index}",
                artist="Artist",
                duration_seconds=180,
                genre="Pop",
            )
        )
        for index in range(3)
    ]
    base_time = datetime.now(UTC)
    search_interaction = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=tracks[0].track_id,
            action=InteractionAction.LIKE,
            source="search",
            created_at=base_time + timedelta(seconds=2),
        )
    )
    first_discovery = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=tracks[1].track_id,
            action=InteractionAction.DISLIKE,
            source="discovery",
            created_at=base_time,
        )
    )
    latest_discovery = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=tracks[2].track_id,
            action=InteractionAction.SUPERLIKE,
            source="discovery",
            created_at=base_time + timedelta(seconds=1),
        )
    )

    undone = interaction_repo.delete_latest_discovery(user.user_id)

    assert undone is not None
    assert undone.interaction_id == latest_discovery.interaction_id
    assert undone.track_id == tracks[2].track_id
    remaining = interaction_repo.list_by_user(user.user_id)
    assert {interaction.interaction_id for interaction in remaining} == {
        search_interaction.interaction_id,
        first_discovery.interaction_id,
    }


def test_playlist_repository_aggregate(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    playlist_repo = SQLitePlaylistRepository(conn)

    plan = plan_repo.save(Plan(name="Solo", initial_monthly_price=10.0))
    user = user_repo.save(
        User(
            email="bob@example.com",
            password_hash="pw",
            display_name="Bob",
            age=30,
            plan_id=plan.plan_id,
        )
    )
    track = track_repo.save(
        Track(
            title="Song A",
            artist="Artist A",
            duration_seconds=200,
            genre="Pop",
        )
    )

    playlist = Playlist(
        user_id=user.user_id,
        name="Favorites",
        description="My best tracks",
        initial_tracks=[track],
    )
    saved_playlist = playlist_repo.save(playlist)
    assert saved_playlist.playlist_id is not None
    assert len(saved_playlist.tracks) == 1
    assert saved_playlist.tracks[0].track_id == track.track_id

    loaded = playlist_repo.find_by_id(saved_playlist.playlist_id)
    assert loaded is not None
    assert len(loaded.tracks) == 1
    assert loaded.tracks[0].title == "Song A"

    user_playlists = playlist_repo.list_by_user(user.user_id)
    assert len(user_playlists) == 1
    assert len(user_playlists[0].tracks) == 1

    image_url = f"/api/playlists/{saved_playlist.playlist_id}/image"
    assert playlist_repo.save_cover_image(
        playlist_id=saved_playlist.playlist_id,
        content_type="image/png",
        image_data=b"\x89PNG\r\n\x1a\nimage",
        cover_image_url=image_url,
    )
    loaded_with_cover = playlist_repo.find_by_id(saved_playlist.playlist_id)
    assert loaded_with_cover is not None
    assert loaded_with_cover.cover_image_url == image_url
    assert playlist_repo.get_cover_image(saved_playlist.playlist_id) == (
        "image/png",
        b"\x89PNG\r\n\x1a\nimage",
    )


def test_jam_and_review_repositories(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    jam_repo = SQLiteJamRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    plan = plan_repo.save(Plan(name="PlanJam", initial_monthly_price=0.0))
    user = user_repo.save(
        User(
            email="host@example.com",
            password_hash="pw",
            display_name="Host",
            age=22,
            plan_id=plan.plan_id,
        )
    )
    track = track_repo.save(
        Track(
            title="Track Jam",
            artist="Jammer",
            duration_seconds=180,
            genre="Indie",
        )
    )

    jam = Jam(host_user_id=user.user_id, room_name="Rock Party")
    saved_jam = jam_repo.save(jam)
    assert saved_jam.jam_id is not None
    assert jam_repo.find_by_code(saved_jam.room_code) is not None

    q_item = JamQueueItem(
        jam_id=saved_jam.jam_id,
        track_id=track.track_id,
        initial_vote_points=3,
    )
    saved_q = jam_repo.save_queue_item(q_item)
    assert saved_q.vote_points == 3

    queue = jam_repo.list_queue(saved_jam.jam_id)
    assert len(queue) == 1
    assert queue[0].track_id == track.track_id

    assert jam_repo.remove_track_from_queue(saved_jam.jam_id, track.track_id) is True
    assert len(jam_repo.list_queue(saved_jam.jam_id)) == 0

    review = ReviewComment(
        user_id=user.user_id,
        track_id=track.track_id,
        initial_rating=5,
        text="Masterpiece!",
        initial_likes_count=10,
    )
    saved_review = review_repo.save(review)
    assert saved_review.review_id is not None
    assert saved_review.rating == 5

    reviews_for_track = review_repo.list_by_track(track.track_id, limit=5)
    assert len(reviews_for_track) == 1
    assert reviews_for_track[0].text == "Masterpiece!"
    assert reviews_for_track[0].author_name == "Host"
    assert reviews_for_track[0].track_title == "Track Jam"
    assert reviews_for_track[0].track_artist == "Jammer"

    top_recent = review_repo.list_top_recent(days=7, limit=3)
    assert len(top_recent) == 1
    assert top_recent[0].likes_count == 10
    assert top_recent[0].author_name == "Host"
    assert top_recent[0].track_title == "Track Jam"

    assert review_repo.has_user_liked(saved_review.review_id, user.user_id) is False
    review_repo.record_like(saved_review.review_id, user.user_id)
    assert review_repo.has_user_liked(saved_review.review_id, user.user_id) is True
    # Idempotency of record_like
    review_repo.record_like(saved_review.review_id, user.user_id)
    assert review_repo.has_user_liked(saved_review.review_id, user.user_id) is True


def test_interaction_repository_atomic_upsert(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    interaction_repo = SQLiteInteractionRepository(conn)

    plan = plan_repo.save(Plan(name="FreePlan", initial_monthly_price=0.0))
    user = user_repo.save(
        User(
            email="upsert@test.com",
            password_hash="pw",
            display_name="Upsert",
            age=20,
            plan_id=plan.plan_id,
        )
    )
    track = track_repo.save(
        Track(title="Song", artist="Art", duration_seconds=120, genre="Pop")
    )

    i1 = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=track.track_id,
            action=InteractionAction.LIKE,
        )
    )
    assert i1.action == InteractionAction.LIKE
    assert i1.interaction_id is not None

    i2 = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=track.track_id,
            action=InteractionAction.DISLIKE,
        )
    )
    assert i2.interaction_id == i1.interaction_id
    assert i2.action == InteractionAction.DISLIKE

    cursor = conn.execute(
        "SELECT * FROM interactions WHERE user_id = ? AND track_id = ?",
        (user.user_id, track.track_id),
    )
    rows = cursor.fetchall()
    assert len(rows) == 1
    assert rows[0]["action"] == InteractionAction.DISLIKE.value


def test_repositories_raise_entity_not_found_on_missing_id(
    conn: sqlite3.Connection,
) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    jam_repo = SQLiteJamRepository(conn)
    playlist_repo = SQLitePlaylistRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    with pytest.raises(EntityNotFoundError) as exc_info:
        plan_repo.save(Plan(plan_id=9999, name="Missing", initial_monthly_price=5.0))
    assert exc_info.value.details.get("entity_name") == "Plan"

    with pytest.raises(EntityNotFoundError) as exc_info:
        user_repo.save(
            User(
                user_id=9999,
                email="missing@x.com",
                password_hash="pw",
                display_name="Miss",
                age=20,
                plan_id=1,
            )
        )
    assert exc_info.value.details.get("entity_name") == "User"

    with pytest.raises(EntityNotFoundError) as exc_info:
        track_repo.save(
            Track(
                track_id=9999,
                title="Missing",
                artist="Nobody",
                duration_seconds=100,
                genre="Pop",
            )
        )
    assert exc_info.value.details.get("entity_name") == "Track"

    with pytest.raises(EntityNotFoundError) as exc_info:
        jam_repo.save(Jam(jam_id=9999, host_user_id=1, room_name="Missing"))
    assert exc_info.value.details.get("entity_name") == "Jam"

    with pytest.raises(EntityNotFoundError) as exc_info:
        playlist_repo.save(Playlist(playlist_id=9999, user_id=1, name="Missing"))
    assert exc_info.value.details.get("entity_name") == "Playlist"

    with pytest.raises(EntityNotFoundError) as exc_info:
        review_repo.save(
            ReviewComment(
                review_id=9999,
                user_id=1,
                track_id=1,
                initial_rating=3,
                text="Missing",
            )
        )
    assert exc_info.value.details.get("entity_name") == "ReviewComment"


def test_jam_repository_advance_playback_atomic(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    jam_repo = SQLiteJamRepository(conn)

    plan = plan_repo.save(Plan(name="PlanJamAdv", initial_monthly_price=0.0))
    user = user_repo.save(
        User(
            email="hostadv@test.com",
            password_hash="pw",
            display_name="AdvHost",
            age=25,
            plan_id=plan.plan_id,
        )
    )
    track1 = track_repo.save(
        Track(title="T1", artist="A1", duration_seconds=100, genre="Pop")
    )
    track2 = track_repo.save(
        Track(title="T2", artist="A2", duration_seconds=150, genre="Pop")
    )

    jam = jam_repo.save(Jam(host_user_id=user.user_id, room_name="JamAdv"))
    jam_repo.save_queue_item(
        JamQueueItem(
            jam_id=jam.jam_id,
            track_id=track1.track_id,
            initial_vote_points=5,
        )
    )
    jam_repo.save_queue_item(
        JamQueueItem(
            jam_id=jam.jam_id,
            track_id=track2.track_id,
            initial_vote_points=2,
        )
    )

    updated_jam = jam_repo.advance_playback(
        jam_id=jam.jam_id,
        new_track_id=track1.track_id,
        removed_track_id=track1.track_id,
    )
    assert updated_jam.current_track_id == track1.track_id

    queue = jam_repo.list_queue(jam.jam_id)
    assert len(queue) == 1
    assert queue[0].track_id == track2.track_id

    with pytest.raises(EntityNotFoundError):
        jam_repo.advance_playback(
            jam_id=9999,
            new_track_id=track2.track_id,
            removed_track_id=track2.track_id,
        )


def test_track_repository_find_by_ids(conn: sqlite3.Connection) -> None:
    track_repo = SQLiteTrackRepository(conn)

    assert track_repo.find_by_ids([]) == {}

    t1 = track_repo.save(
        Track(title="Track 1", artist="Art 1", duration_seconds=100, genre="Rock")
    )
    t2 = track_repo.save(
        Track(title="Track 2", artist="Art 2", duration_seconds=200, genre="Jazz")
    )

    tracks_map = track_repo.find_by_ids([t1.track_id, t2.track_id, 9999, t1.track_id])
    assert len(tracks_map) == 2
    assert t1.track_id in tracks_map
    assert t2.track_id in tracks_map
    assert tracks_map[t1.track_id].title == "Track 1"
    assert tracks_map[t2.track_id].title == "Track 2"


def test_counts_in_user_and_track_repositories(conn: sqlite3.Connection) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)

    assert user_repo.count_all() == 0
    assert track_repo.count_all() == 0
    assert track_repo.count_active() == 0

    plan = plan_repo.save(Plan(name="CountPlan", initial_monthly_price=0.0))
    user_repo.save(
        User(
            email="u1@test.com",
            password_hash="pw",
            display_name="U1",
            age=20,
            plan_id=plan.plan_id,
        )
    )
    user_repo.save(
        User(
            email="u2@test.com",
            password_hash="pw",
            display_name="U2",
            age=25,
            plan_id=plan.plan_id,
        )
    )

    assert user_repo.count_all() == 2

    track_repo.save(
        Track(title="Active Track", artist="Art", duration_seconds=100, genre="Pop")
    )
    track_repo.save(
        Track(
            title="Deleted Track",
            artist="Art",
            duration_seconds=100,
            genre="Pop",
            is_deleted=True,
        )
    )

    assert track_repo.count_all() == 2
    assert track_repo.count_active() == 1


def test_audit_log_repository(conn: sqlite3.Connection) -> None:
    audit_repo = SQLiteAuditLogRepository(conn)
    assert audit_repo.list_all() == []

    audit_repo.log_event("EVENT_A", "SUCCESS")
    audit_repo.log_event("EVENT_B", "FAILED")

    logs = audit_repo.list_all()
    assert len(logs) == 2
    assert logs[0].event == "EVENT_A"
    assert logs[0].status == "SUCCESS"
    assert logs[1].event == "EVENT_B"
    assert logs[1].status == "FAILED"


def test_plan_and_user_repositories_update_and_edge_cases(
    conn: sqlite3.Connection,
) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)

    assert plan_repo.find_by_id(9999) is None
    assert plan_repo.find_by_name("NonExistent") is None
    assert plan_repo.list_all() == []

    p1 = plan_repo.save(
        Plan(name="Basic", initial_monthly_price=5.0, initial_max_profiles=1)
    )
    p2 = plan_repo.save(
        Plan(name="Premium", initial_monthly_price=15.0, initial_max_profiles=2)
    )

    updated_p1 = Plan(
        plan_id=p1.plan_id,
        name="Basic Plus",
        initial_monthly_price=7.5,
        initial_max_profiles=2,
    )
    saved_p1 = plan_repo.save(updated_p1)
    assert saved_p1.name == "Basic Plus"
    assert saved_p1.monthly_price == 7.5
    assert saved_p1.max_profiles == 2

    all_plans = plan_repo.list_all()
    assert len(all_plans) == 2
    assert all_plans[0].name == "Basic Plus"
    assert all_plans[1].plan_id == p2.plan_id

    assert user_repo.find_by_id(9999) is None
    assert user_repo.find_by_email("nobody@example.com") is None
    assert user_repo.delete(9999) is False

    user = user_repo.save(
        User(
            email="alice@example.com",
            password_hash="hash1",
            display_name="Alice",
            age=28,
            plan_id=p1.plan_id,
            blocked_genres=frozenset(),
            is_admin=False,
        )
    )
    assert user.user_id is not None

    updated_user = User(
        user_id=user.user_id,
        email="alice.new@example.com",
        password_hash="hash2",
        display_name="Alice Updated",
        age=29,
        plan_id=p2.plan_id,
        spotify_id="sp_alice_99",
        blocked_genres=frozenset({"country", "jazz"}),
        is_admin=True,
    )
    saved_updated_user = user_repo.save(updated_user)
    assert saved_updated_user.email == "alice.new@example.com"
    assert saved_updated_user.display_name == "Alice Updated"
    assert saved_updated_user.age == 29
    assert saved_updated_user.plan_id == p2.plan_id
    assert saved_updated_user.spotify_id == "sp_alice_99"
    assert saved_updated_user.blocked_genres == frozenset({"country", "jazz"})
    assert saved_updated_user.is_admin is True


def test_track_repository_update_and_comprehensive_filters(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)

    assert track_repo.find_by_id(9999) is None

    t1 = track_repo.save(
        Track(
            title="Stairway to Heaven",
            artist="Led Zeppelin",
            album="Led Zeppelin IV",
            duration_seconds=482,
            genre="Rock",
            release_year=1971,
            explicit=False,
        )
    )
    t2 = track_repo.save(
        Track(
            title="HUMBLE.",
            artist="Kendrick Lamar",
            album="DAMN.",
            duration_seconds=177,
            genre="Hip Hop",
            release_year=2017,
            explicit=True,
        )
    )
    t3 = track_repo.save(
        Track(
            title="Deleted Song",
            artist="Led Zeppelin",
            album="Coda",
            duration_seconds=200,
            genre="Rock",
            release_year=1982,
            is_deleted=False,
        )
    )

    assert t1.track_id is not None
    assert t2.track_id is not None
    assert t3.track_id is not None

    # Update t3 to mark deleted and change metadata
    t3_updated = Track(
        track_id=t3.track_id,
        title="Deleted Song Updated",
        artist="Led Zeppelin",
        album="Coda Deluxe",
        duration_seconds=210,
        genre="Rock",
        release_year=1982,
        spotify_id="sp_t3",
        explicit=True,
        is_deleted=True,
    )
    saved_t3 = track_repo.save(t3_updated)
    assert saved_t3.is_deleted is True
    assert saved_t3.title == "Deleted Song Updated"
    assert saved_t3.spotify_id == "sp_t3"

    # list_active with excluded_ids and excluded_genres
    active_filtered = track_repo.list_active(
        limit=10,
        excluded_genres=["Hip Hop", "  "],
        excluded_ids=[9999],
    )
    assert len(active_filtered) == 1
    assert active_filtered[0].track_id == t1.track_id

    active_excluding_t1 = track_repo.list_active(
        limit=10,
        excluded_ids=[t1.track_id],
    )
    assert len(active_excluding_t1) == 1
    assert active_excluding_t1[0].track_id == t2.track_id

    # find_by_filters: query, artist, genre, year, pagination, and deleted exclusion
    assert len(track_repo.find_by_filters()) == 2
    assert len(track_repo.find_by_filters(query="heaven")) == 1
    assert len(track_repo.find_by_filters(artist="kendrick")) == 1
    assert len(track_repo.find_by_filters(genre="rock")) == 1
    assert len(track_repo.find_by_filters(year=2017)) == 1
    assert len(track_repo.find_by_filters(year=1982)) == 0  # t3 is deleted
    deleted_found = track_repo.find_by_filters(year=1982, include_deleted=True)
    assert len(deleted_found) == 1
    assert deleted_found[0].track_id == t3.track_id
    assert deleted_found[0].is_deleted is True
    assert all(t.track_id != t3.track_id for t in track_repo.list_active(limit=10))
    assert len(track_repo.find_by_filters(limit=1, offset=1)) == 1


def test_playlist_jam_review_interaction_updates_and_missing_cases(
    conn: sqlite3.Connection,
) -> None:
    plan_repo = SQLitePlanRepository(conn)
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    playlist_repo = SQLitePlaylistRepository(conn)
    jam_repo = SQLiteJamRepository(conn)
    review_repo = SQLiteReviewRepository(conn)
    interaction_repo = SQLiteInteractionRepository(conn)

    plan = plan_repo.save(Plan(name="AllInOne", initial_monthly_price=10.0))
    user = user_repo.save(
        User(
            email="tester@example.com",
            password_hash="pw",
            display_name="Tester",
            age=24,
            plan_id=plan.plan_id,
        )
    )
    t1 = track_repo.save(
        Track(title="T1", artist="A1", duration_seconds=180, genre="Pop")
    )
    t2 = track_repo.save(
        Track(title="T2", artist="A2", duration_seconds=200, genre="Rock")
    )
    assert user.user_id is not None
    assert t1.track_id is not None
    assert t2.track_id is not None

    # Playlist missing & update replacing tracks
    assert playlist_repo.find_by_id(9999) is None
    pl = playlist_repo.save(
        Playlist(
            user_id=user.user_id,
            name="Initial PL",
            description="Desc 1",
            initial_tracks=[t1],
        )
    )
    assert pl.playlist_id is not None
    updated_pl = playlist_repo.save(
        Playlist(
            playlist_id=pl.playlist_id,
            user_id=user.user_id,
            name="Updated PL",
            description="Desc 2",
            spotify_playlist_id="spotify:playlist:abc",
            is_exported=True,
            initial_tracks=[t2],
        )
    )
    assert updated_pl.name == "Updated PL"
    assert updated_pl.is_exported is True
    assert len(updated_pl.tracks) == 1
    assert updated_pl.tracks[0].track_id == t2.track_id

    # Jam missing, update, queue upsert, and remove missing
    assert jam_repo.find_by_id(9999) is None
    assert jam_repo.find_by_code("MISSINGCODE") is None
    assert jam_repo.find_queue_item(9999, 9999) is None
    assert jam_repo.remove_track_from_queue(9999, 9999) is False

    jam = jam_repo.save(Jam(host_user_id=user.user_id, room_name="Room 1"))
    assert jam.jam_id is not None

    q1 = jam_repo.save_queue_item(
        JamQueueItem(jam_id=jam.jam_id, track_id=t1.track_id, initial_vote_points=1)
    )
    assert q1.vote_points == 1

    # Upsert existing queue item updates vote_points
    q1_updated = jam_repo.save_queue_item(
        JamQueueItem(jam_id=jam.jam_id, track_id=t1.track_id, initial_vote_points=7)
    )
    assert q1_updated.vote_points == 7

    # Update Jam state (e.g. closing jam)
    jam_closed = jam_repo.save(
        Jam(
            jam_id=jam.jam_id,
            host_user_id=user.user_id,
            room_name="Room 1 Closed",
            room_code=jam.room_code,
            is_active=False,
            current_track_id=t1.track_id,
        )
    )
    assert jam_closed.is_active is False
    assert jam_closed.current_track_id == t1.track_id
    # Inactive jam should not be returned by find_by_code
    assert jam_repo.find_by_code(jam.room_code) is None

    # Review missing & update existing review
    assert review_repo.find_by_id(9999) is None
    rev = review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=t1.track_id,
            initial_rating=4,
            text="Good track",
            initial_likes_count=0,
        )
    )
    assert rev.review_id is not None
    rev_updated = review_repo.save(
        ReviewComment(
            review_id=rev.review_id,
            user_id=user.user_id,
            track_id=t1.track_id,
            initial_rating=5,
            text="Great track!",
            initial_likes_count=3,
            is_deleted=True,
        )
    )
    assert rev_updated.rating == 5
    assert rev_updated.likes_count == 3
    assert rev_updated.is_deleted is True
    # Deleted review excluded from list_by_track and list_top_recent
    assert review_repo.list_by_track(t1.track_id, limit=10) == []
    assert review_repo.list_top_recent(days=7, limit=10) == []

    # Interaction find_by_user_and_track and list_by_user with and without action filter
    assert interaction_repo.find_by_user_and_track(user.user_id, 9999) is None
    interaction_repo.save(
        Interaction(
            user_id=user.user_id, track_id=t1.track_id, action=InteractionAction.LIKE
        )
    )
    interaction_repo.save(
        Interaction(
            user_id=user.user_id, track_id=t2.track_id, action=InteractionAction.DISLIKE
        )
    )
    all_user_interactions = interaction_repo.list_by_user(user.user_id)
    assert len(all_user_interactions) == 2
    dislike_interactions = interaction_repo.list_by_user(
        user.user_id, action=InteractionAction.DISLIKE
    )
    assert len(dislike_interactions) == 1
    assert dislike_interactions[0].track_id == t2.track_id

    # Deleting a Jam sets jam_id to NULL on interactions instead of cascading deletion
    jam_for_fk = jam_repo.save(Jam(host_user_id=user.user_id, room_name="FK Test Jam"))
    interaction_with_jam = interaction_repo.save(
        Interaction(
            user_id=user.user_id,
            track_id=t1.track_id,
            action=InteractionAction.LIKE,
            source="jam",
            jam_id=jam_for_fk.jam_id,
        )
    )
    assert interaction_with_jam.jam_id == jam_for_fk.jam_id
    conn.execute("DELETE FROM jams WHERE jam_id = ?", (jam_for_fk.jam_id,))
    conn.commit()
    persisted = interaction_repo.find_by_user_and_track(user.user_id, t1.track_id)
    assert persisted is not None
    assert persisted.jam_id is None
    assert persisted.action == InteractionAction.LIKE


def test_track_repository_rating_filters_and_sorting(
    conn: sqlite3.Connection,
) -> None:
    plan = SQLitePlanRepository(conn).save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    u1 = user_repo.save(
        User(
            email="r1@test.com",
            password_hash="h",
            display_name="R1",
            age=22,
            plan_id=plan.plan_id,
        )
    )
    u2 = user_repo.save(
        User(
            email="r2@test.com",
            password_hash="h",
            display_name="R2",
            age=23,
            plan_id=plan.plan_id,
        )
    )
    assert u1.user_id is not None
    assert u2.user_id is not None

    t_high = track_repo.save(
        Track(title="High", artist="Band", duration_seconds=180, genre="Rock")
    )
    t_mid = track_repo.save(
        Track(title="Mid", artist="Band", duration_seconds=180, genre="Rock")
    )
    t_unrated = track_repo.save(
        Track(title="Unrated", artist="Band", duration_seconds=180, genre="Rock")
    )
    assert t_high.track_id is not None
    assert t_mid.track_id is not None
    assert t_unrated.track_id is not None

    review_repo.save(
        ReviewComment(
            user_id=u1.user_id, track_id=t_high.track_id, initial_rating=5, text="Top"
        )
    )
    review_repo.save(
        ReviewComment(
            user_id=u2.user_id, track_id=t_high.track_id, initial_rating=4, text="Good"
        )
    )
    review_repo.save(
        ReviewComment(
            user_id=u1.user_id, track_id=t_mid.track_id, initial_rating=2, text="Meh"
        )
    )
    # Soft-deleted review should be ignored in aggregation
    deleted_rev = review_repo.save(
        ReviewComment(
            user_id=u2.user_id,
            track_id=t_mid.track_id,
            initial_rating=5,
            text="Deleted",
        )
    )
    assert deleted_rev.review_id is not None
    review_repo.delete(deleted_rev.review_id)

    desc_tracks = track_repo.find_by_filters(sort_by="rating_desc")
    assert [t.title for t in desc_tracks] == ["High", "Mid", "Unrated"]
    assert desc_tracks[0].average_rating == 4.5
    assert desc_tracks[0].review_count == 2
    assert desc_tracks[1].average_rating == 2.0
    assert desc_tracks[1].review_count == 1
    assert desc_tracks[2].average_rating is None
    assert desc_tracks[2].review_count == 0

    asc_tracks = track_repo.find_by_filters(sort_by="rating_asc")
    assert [t.title for t in asc_tracks] == ["Mid", "High", "Unrated"]

    filtered = track_repo.find_by_filters(min_rating=4.0)
    assert [t.title for t in filtered] == ["High"]


def test_review_repository_sorting_days_none_and_deleted_track_exclusion(
    conn: sqlite3.Connection,
) -> None:
    plan = SQLitePlanRepository(conn).save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    u1 = user_repo.save(
        User(
            email="rev1@test.com",
            password_hash="h",
            display_name="Rev1",
            age=24,
            plan_id=plan.plan_id,
        )
    )
    u2 = user_repo.save(
        User(
            email="rev2@test.com",
            password_hash="h",
            display_name="Rev2",
            age=25,
            plan_id=plan.plan_id,
        )
    )
    assert u1.user_id is not None
    assert u2.user_id is not None

    active_track = track_repo.save(
        Track(title="Active", artist="A", duration_seconds=200, genre="Pop")
    )
    deleted_track = track_repo.save(
        Track(
            title="Gone",
            artist="B",
            duration_seconds=200,
            genre="Pop",
            is_deleted=True,
        )
    )
    assert active_track.track_id is not None
    assert deleted_track.track_id is not None

    r_old_low = review_repo.save(
        ReviewComment(
            user_id=u1.user_id,
            track_id=active_track.track_id,
            initial_rating=2,
            text="Old low",
            initial_likes_count=10,
            created_at=datetime(2020, 1, 1, tzinfo=UTC),
        )
    )
    r_new_high = review_repo.save(
        ReviewComment(
            user_id=u2.user_id,
            track_id=active_track.track_id,
            initial_rating=5,
            text="New high",
            initial_likes_count=1,
            created_at=datetime.now(UTC),
        )
    )
    review_repo.save(
        ReviewComment(
            user_id=u1.user_id,
            track_id=deleted_track.track_id,
            initial_rating=5,
            text="Should not leak",
            created_at=datetime.now(UTC),
        )
    )

    assert [
        r.review_id
        for r in review_repo.list_top_recent(days=None, limit=10, sort_by="rating_desc")
    ] == [r_new_high.review_id, r_old_low.review_id]
    assert [
        r.review_id
        for r in review_repo.list_top_recent(days=None, limit=10, sort_by="rating_asc")
    ] == [r_old_low.review_id, r_new_high.review_id]
    assert [
        r.review_id
        for r in review_repo.list_top_recent(days=7, limit=10, sort_by="likes")
    ] == [r_new_high.review_id]

    assert [
        r.review_id
        for r in review_repo.list_by_track(
            active_track.track_id, limit=10, sort_by="rating_asc"
        )
    ] == [r_old_low.review_id, r_new_high.review_id]
    assert review_repo.list_by_track(deleted_track.track_id, limit=10) == []
    assert [r.track_id for r in review_repo.list_by_user(u1.user_id)] == [
        active_track.track_id
    ]


def test_track_repository_admin_catalog_metrics_and_blocked_metrics(
    conn: sqlite3.Connection,
) -> None:
    plan = SQLitePlanRepository(conn).save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    user_repo = SQLiteUserRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    interaction_repo = SQLiteInteractionRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    u1 = user_repo.save(
        User(
            email="adm1@test.com",
            password_hash="h",
            display_name="A1",
            age=24,
            plan_id=plan.plan_id,
        )
    )
    u2 = user_repo.save(
        User(
            email="adm2@test.com",
            password_hash="h",
            display_name="A2",
            age=25,
            plan_id=plan.plan_id,
        )
    )
    assert u1.user_id is not None
    assert u2.user_id is not None

    t1 = track_repo.save(
        Track(title="Loved Track", artist="Alpha", duration_seconds=200, genre="Pop")
    )
    t2 = track_repo.save(
        Track(title="Disliked Track", artist="Beta", duration_seconds=210, genre="Rock")
    )
    t3 = track_repo.save(
        Track(
            title="Blocked Track",
            artist="Gamma",
            duration_seconds=190,
            genre="Metal",
            is_deleted=True,
        )
    )
    assert t1.track_id is not None
    assert t2.track_id is not None
    assert t3.track_id is not None

    interaction_repo.save(
        Interaction(
            user_id=u1.user_id, track_id=t1.track_id, action=InteractionAction.SUPERLIKE
        )
    )
    interaction_repo.save(
        Interaction(
            user_id=u2.user_id, track_id=t1.track_id, action=InteractionAction.LIKE
        )
    )
    interaction_repo.save(
        Interaction(
            user_id=u1.user_id, track_id=t2.track_id, action=InteractionAction.DISLIKE
        )
    )
    interaction_repo.save(
        Interaction(
            user_id=u2.user_id, track_id=t2.track_id, action=InteractionAction.DISLIKE
        )
    )
    interaction_repo.save(
        Interaction(
            user_id=u1.user_id, track_id=t3.track_id, action=InteractionAction.DISLIKE
        )
    )
    review_repo.save(
        ReviewComment(
            user_id=u1.user_id, track_id=t1.track_id, initial_rating=5, text="Great"
        )
    )

    by_dislikes = track_repo.list_admin_catalog(sort_by="dislikes_desc")
    assert [t.title for t in by_dislikes] == ["Disliked Track", "Loved Track"]
    assert by_dislikes[0].dislikes_count == 2
    assert by_dislikes[1].superlikes_count == 1
    assert by_dislikes[1].likes_count == 1
    assert by_dislikes[1].average_rating == 5.0
    assert by_dislikes[1].review_count == 1

    min_dislikes = track_repo.list_admin_catalog(min_dislikes=2)
    assert [t.title for t in min_dislikes] == ["Disliked Track"]

    with_deleted = track_repo.list_admin_catalog(include_deleted=True, query="Blocked")
    assert [t.title for t in with_deleted] == ["Blocked Track"]

    blocked = track_repo.list_blocked_with_metrics()
    assert len(blocked) == 1
    assert blocked[0].track_id == t3.track_id
    assert blocked[0].dislikes_count == 1


def test_track_repository_genre_dictionary_filters_and_sampling(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)
    samples = [
        ("Hip Hop Track", "hip-hop"),
        ("RnB Track", "r&b"),
        ("Forro Track", "forro"),
        ("Axe Track", "axe"),
        ("Tropical Track", "música tropical"),
        ("Rock Track", "rock"),
    ]
    for idx, (title, genre) in enumerate(samples, start=1):
        track_repo.save(
            Track(
                title=title,
                artist=f"Artist {idx}",
                duration_seconds=180,
                genre=genre,
            )
        )

    assert [t.title for t in track_repo.find_by_filters(genre="Hip Hop")] == [
        "Hip Hop Track"
    ]
    assert [t.title for t in track_repo.find_by_filters(genre="R&B")] == ["RnB Track"]
    assert [t.title for t in track_repo.find_by_filters(genre="Forró")] == [
        "Forro Track"
    ]
    assert [t.title for t in track_repo.find_by_filters(genre="Axé")] == ["Axe Track"]
    assert [t.title for t in track_repo.find_by_filters(genre="Latin")] == [
        "Tropical Track"
    ]

    # Exercise preferred_genres + excluded_genres sampling path (> limit * 2 rows span)
    for extra in range(10):
        track_repo.save(
            Track(
                title=f"Filler {extra}",
                artist="Filler",
                duration_seconds=180,
                genre="pop",
            )
        )

    active = track_repo.list_active(
        limit=4,
        preferred_genres=("Hip Hop",),
        excluded_genres=("R&B", "Latin"),
    )
    active_genres = {t.genre for t in active}
    assert "r&b" not in active_genres
    assert "música tropical" not in active_genres
    assert "hip-hop" in active_genres


def test_list_active_random_sampling_handles_sparse_ids_and_clustered_genres(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)
    for idx in range(1, 121):
        genre = "forro" if 40 <= idx <= 100 else "pop"
        track_repo.save(
            Track(
                title=f"Track {idx}",
                artist=f"Artist {idx}",
                duration_seconds=180,
                genre=genre,
            )
        )
    conn.execute(
        """
        INSERT INTO tracks (
            track_id, title, artist, duration_seconds, genre, explicit, is_deleted, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            10_000_000,
            "Outlier Pop",
            "Artist Outlier",
            180,
            "pop",
            0,
            0,
            datetime.now(UTC).isoformat(),
        ),
    )
    conn.commit()

    lowest_five_forro = [40, 41, 42, 43, 44]
    sampled_forro_batches: list[list[int]] = []
    for _ in range(6):
        tracks = track_repo.list_active(limit=10, preferred_genres=("Forró",))
        assert len(tracks) == 10
        ids = [t.track_id for t in tracks if t.track_id is not None]
        assert len(set(ids)) == 10
        forro_ids = [
            t.track_id for t in tracks if t.genre == "forro" and t.track_id is not None
        ]
        assert len(forro_ids) >= 5
        sampled_forro_batches.append(forro_ids[:5])

    assert any(batch != lowest_five_forro for batch in sampled_forro_batches)
    all_seen_forro = {tid for batch in sampled_forro_batches for tid in batch}
    assert any(tid > 55 for tid in all_seen_forro)


def test_list_active_filtered_random_sampling_with_country_genre_duration_and_preferences(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)
    for idx in range(1, 161):
        track_repo.save(
            Track(
                title=f"AA Brasil {idx:03d}",
                artist=f"Artista BR {idx:03d}",
                duration_seconds=180,
                genre="rock" if idx % 2 == 0 else "pop",
                country="BR",
            )
        )
    for idx in range(161, 221):
        track_repo.save(
            Track(
                title=f"US Track {idx:03d}",
                artist=f"US Artist {idx:03d}",
                duration_seconds=180,
                genre="rock",
                country="US",
            )
        )
    for idx in range(221, 241):
        track_repo.save(
            Track(
                title=f"Long BR {idx:03d}",
                artist="Artista Longo",
                duration_seconds=360,
                genre="rock",
                country="BR",
            )
        )

    excluded = [1, 2, 3]
    lowest_twenty_br = list(range(4, 24))
    seen_batches: list[list[int]] = []
    seen_genres: set[str] = set()
    for _ in range(6):
        tracks = track_repo.list_active(
            limit=20,
            country=["Brasil"],
            preferred_genres=("Rock",),
            excluded_ids=excluded,
            max_duration_seconds=240,
        )
        assert len(tracks) == 20
        batch_ids = [t.track_id for t in tracks if t.track_id is not None]
        assert len(set(batch_ids)) == 20
        assert all(t.country == "BR" for t in tracks)
        assert all(t.duration_seconds <= 240 for t in tracks)
        assert set(batch_ids).isdisjoint(excluded)
        assert sum(1 for t in tracks if t.genre == "rock") >= 10
        seen_genres.update(t.genre for t in tracks)
        seen_batches.append(batch_ids)

    assert any(batch != lowest_twenty_br for batch in seen_batches)
    assert any(tid > 60 for batch in seen_batches for tid in batch)
    assert "pop" in seen_genres
    assert "rock" in seen_genres
    assert (
        track_repo.list_active(
            limit=20,
            country=["Brasil"],
            genre=["NonexistentGenre"],
        )
        == []
    )


def test_track_repository_persists_and_filters_album_country_and_duration(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)
    short_br = track_repo.save(
        Track(
            title="Curta",
            artist="Banda BR",
            album="Acústico Rio",
            duration_seconds=120,
            genre="MPB",
            country="BR",
        )
    )
    long_us = track_repo.save(
        Track(
            title="Longa",
            artist="US Band",
            album="Midnight Echoes",
            duration_seconds=360,
            genre="Rock",
            country="US",
        )
    )

    assert short_br.album == "Acústico Rio"
    assert long_us.album == "Midnight Echoes"
    assert [t.track_id for t in track_repo.find_by_filters(album="Acústico")] == [
        short_br.track_id
    ]
    assert [t.track_id for t in track_repo.find_by_filters(country="Brasil")] == [
        short_br.track_id
    ]
    assert [
        t.track_id
        for t in track_repo.find_by_filters(
            min_duration_seconds=100, max_duration_seconds=200
        )
    ] == [short_br.track_id]
    assert [
        t.track_id for t in track_repo.find_by_filters(min_duration_seconds=300)
    ] == [long_us.track_id]

    # Updating album persists
    short_br.album = "Acústico Ao Vivo"
    updated = track_repo.save(short_br)
    assert updated.album == "Acústico Ao Vivo"
    assert [t.track_id for t in track_repo.find_by_filters(album="Ao Vivo")] == [
        short_br.track_id
    ]


def test_list_active_populates_average_rating_and_affects_recommendation_score(
    conn: sqlite3.Connection,
) -> None:
    from app.domain.services.recommendation import score_track_for_user

    user_repo = SQLiteUserRepository(conn)
    plan_repo = SQLitePlanRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    plan = plan_repo.save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    assert plan.plan_id is not None

    user = user_repo.save(
        User(
            email="rater@ribbit.com",
            password_hash="pw",
            display_name="Rater",
            age=25,
            plan_id=plan.plan_id,
        )
    )
    assert user.user_id is not None

    high_track = track_repo.save(
        Track(title="Loved", artist="Artist", duration_seconds=180, genre="Pop")
    )
    low_track = track_repo.save(
        Track(title="Disliked", artist="Artist", duration_seconds=180, genre="Pop")
    )
    assert high_track.track_id is not None
    assert low_track.track_id is not None

    review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=high_track.track_id,
            initial_rating=5,
            text="Amazing!",
        )
    )
    review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=low_track.track_id,
            initial_rating=1,
            text="Meh",
        )
    )
    deleted_review = review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=low_track.track_id,
            initial_rating=5,
            text="Deleted",
            is_deleted=True,
        )
    )
    assert deleted_review.is_deleted is True

    active = {t.track_id: t for t in track_repo.list_active(limit=10)}
    assert active[high_track.track_id].average_rating == 5.0
    assert active[high_track.track_id].review_count == 1
    assert active[low_track.track_id].average_rating == 1.0
    assert active[low_track.track_id].review_count == 1
    assert score_track_for_user(
        active[high_track.track_id], user
    ) > score_track_for_user(active[low_track.track_id], user)


def test_bulk_upsert_tracks_persists_album_and_deduplicates(
    conn: sqlite3.Connection,
) -> None:
    track_repo = SQLiteTrackRepository(conn)

    assert track_repo.bulk_upsert_tracks([]) == (0, 0)

    initial_tracks = [
        Track(
            spotify_id="sp-1",
            title="Track One",
            artist="Artist Alpha",
            album="Album One",
            duration_seconds=200,
            genre="Pop",
            country="US",
            release_year=2022,
        ),
        Track(
            spotify_id=None,
            title="Track Two",
            artist="Artist Beta",
            album="Album Two",
            duration_seconds=220,
            genre="Rock",
            country="BR",
            release_year=2023,
        ),
    ]
    inserted, updated = track_repo.bulk_upsert_tracks(initial_tracks)
    assert (inserted, updated) == (2, 0)

    all_tracks = track_repo.find_by_filters(limit=10)
    by_title = {t.title: t for t in all_tracks}
    assert by_title["Track One"].album == "Album One"
    assert by_title["Track Two"].album == "Album Two"

    # Dedup by spotify_id and case-insensitive (title, artist), while inserting a new one
    dup_and_new = [
        Track(
            spotify_id="sp-1",
            title="Different Title",
            artist="Different Artist",
            album="Other Album",
            duration_seconds=180,
            genre="Pop",
        ),
        Track(
            spotify_id="sp-new-for-dup-title",
            title="  track two  ".strip().upper(),
            artist="ARTIST BETA",
            album="Other Album",
            duration_seconds=180,
            genre="Rock",
        ),
        Track(
            spotify_id="sp-3",
            title="Track Three",
            artist="Artist Gamma",
            album="Album Three",
            duration_seconds=240,
            genre="Jazz",
        ),
    ]
    inserted_2, updated_2 = track_repo.bulk_upsert_tracks(dup_and_new)
    assert (inserted_2, updated_2) == (1, 0)
    assert len(track_repo.find_by_filters(limit=10)) == 3


def test_fetch_random_probes_wrap_around_and_review_metrics(
    conn: sqlite3.Connection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.infrastructure.repositories.track_repository as track_repo_mod

    user_repo = SQLiteUserRepository(conn)
    plan_repo = SQLitePlanRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    plan = plan_repo.save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    assert plan.plan_id is not None
    user = user_repo.save(
        User(
            email="probe@ribbit.com",
            password_hash="pw",
            display_name="Prober",
            age=28,
            plan_id=plan.plan_id,
        )
    )
    assert user.user_id is not None

    saved_tracks: list[Track] = []
    for idx in range(10):
        t = track_repo.save(
            Track(
                title=f"Probe Track {idx}",
                artist=f"Probe Artist {idx}",
                duration_seconds=180 + idx,
                genre="Indie",
            )
        )
        saved_tracks.append(t)

    first_id = saved_tracks[0].track_id
    last_id = saved_tracks[-1].track_id
    assert first_id is not None and last_id is not None

    review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=last_id,
            initial_rating=4,
            text="Solid",
        )
    )

    assert (
        track_repo._fetch_random_probes("is_deleted = 0", [], target=0, seen_ids=set())
        == []
    )

    # Force start_id=last_id with target>16 (per_probe=2) to trigger wrap-around
    monkeypatch.setattr(track_repo_mod, "_RANDOM_ORDER_MAX_ROWS", 4)
    with monkeypatch.context() as m:
        m.setattr(track_repo_mod.random, "randint", lambda a, b: b)
        probed_rows = track_repo._fetch_random_probes(
            "is_deleted = 0", [], target=18, seen_ids=set()
        )
    probed_ids = {int(r["track_id"]) for r in probed_rows}
    assert last_id in probed_ids
    assert any(tid < last_id for tid in probed_ids)
    assert len(probed_rows) >= 2

    # Also exercise list_active using _fetch_random_probes path and _attach_review_metrics
    active = track_repo.list_active(limit=4)
    assert 1 <= len(active) <= 4
    attached = track_repo._attach_review_metrics([saved_tracks[-1]])
    assert attached[0].average_rating == 4.0
    assert attached[0].review_count == 1


def test_track_repository_helper_functions_and_empty_list_active(
    conn: sqlite3.Connection,
) -> None:
    from app.infrastructure.repositories.track_repository import (
        _append_like_clause,
        _normalize_year_sequence,
        _sqlite_translate,
        _to_flexible_like,
    )

    assert _normalize_year_sequence(None) == []
    assert _normalize_year_sequence(2024) == [2024]
    assert _normalize_year_sequence([2020, " 02021 ", "bad", None]) == [2020, 2021]  # type: ignore[list-item]

    assert _sqlite_translate(None, "abc", "xyz") is None
    assert _sqlite_translate("abca", "ac", "1") == "1b1"

    assert _to_flexible_like("ab") == "ab"
    assert _to_flexible_like("  ab ") == "ab"
    assert _to_flexible_like("cafe") == "__f_"

    conditions: list[str] = []
    params: list[object] = []
    _append_like_clause(conditions, params, "artist", ["xy"])
    assert conditions == ["(lower(artist) LIKE ?)"]
    assert params == ["%xy%"]

    track_repo = SQLiteTrackRepository(conn)
    assert track_repo.list_active(limit=10) == []


def test_list_active_ignores_soft_deleted_reviews_and_filters_album_duration(
    conn: sqlite3.Connection,
) -> None:
    user_repo = SQLiteUserRepository(conn)
    plan_repo = SQLitePlanRepository(conn)
    track_repo = SQLiteTrackRepository(conn)
    review_repo = SQLiteReviewRepository(conn)

    plan = plan_repo.save(
        Plan(name="Free", initial_monthly_price=0.0, initial_max_profiles=1)
    )
    assert plan.plan_id is not None
    user = user_repo.save(
        User(
            email="softdel@ribbit.com",
            password_hash="pw",
            display_name="SoftDel",
            age=22,
            plan_id=plan.plan_id,
        )
    )
    assert user.user_id is not None

    t1 = track_repo.save(
        Track(
            title="Short Song",
            artist="Band",
            album="Target Album",
            duration_seconds=120,
            genre="Pop",
        )
    )
    t2 = track_repo.save(
        Track(
            title="Mid Song",
            artist="Band",
            album="Target Album",
            duration_seconds=210,
            genre="Pop",
        )
    )
    t3 = track_repo.save(
        Track(
            title="Long Song",
            artist="Band",
            album="Target Album",
            duration_seconds=350,
            genre="Pop",
        )
    )
    t4 = track_repo.save(
        Track(
            title="Other Album Song",
            artist="Band",
            album="Other Album",
            duration_seconds=210,
            genre="Pop",
        )
    )
    assert t1.track_id is not None and t2.track_id is not None
    assert t3.track_id is not None and t4.track_id is not None

    review_repo.save(
        ReviewComment(
            user_id=user.user_id,
            track_id=t2.track_id,
            initial_rating=2,
            text="Deleted review",
            is_deleted=True,
        )
    )

    active = {t.track_id: t for t in track_repo.list_active(limit=10)}
    assert active[t2.track_id].average_rating is None
    assert active[t2.track_id].review_count == 0

    filtered = track_repo.find_by_filters(
        album="Target Album",
        min_duration_seconds=180,
        max_duration_seconds=250,
    )
    assert [t.track_id for t in filtered] == [t2.track_id]
