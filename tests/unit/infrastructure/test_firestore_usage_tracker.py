"""Unit tests for FirestoreUsageTracker."""

import sqlite3
from datetime import UTC, datetime, timedelta
lazy from collections.abc import Iterator

import pytest

from app.infrastructure.repositories import SCHEMA_PATH
from app.infrastructure.repositories.firestore_usage_tracker import (
    FirestoreUsageTracker,
)


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    connection.commit()
    yield connection
    connection.close()


@pytest.fixture
def bare_conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


def test_record_ignores_non_positive_increments() -> None:
    tracker = FirestoreUsageTracker()

    tracker.record(reads=0, writes=-3, deletes=0, egress_bytes=-100)
    assert tracker._pending == {}

    tracker.record(reads=2, writes=-5, deletes=1, egress_bytes=0)
    today_key = tracker._today_key()
    assert tracker._pending == {today_key: [2, 0, 1, 0]}


def test_record_sql_statement_ignores_non_verb_and_non_synced_sql() -> None:
    tracker = FirestoreUsageTracker()

    tracker.record_sql_statement("")
    tracker.record_sql_statement("PRAGMA foreign_keys = ON;")
    tracker.record_sql_statement("SELECT * FROM sqlite_master")
    tracker.record_sql_statement("SELECT * FROM firestore_usage_counters")
    tracker.record_sql_statement("SELECT * FROM tracks")
    tracker.record_sql_statement("EXPLAIN QUERY PLAN SELECT * FROM users")
    assert tracker._pending == {}

    tracker.record_sql_statement("SELECT * FROM users WHERE user_id = 1")
    tracker.record_sql_statement("INSERT INTO reviews (review_id) VALUES (1)")
    tracker.record_sql_statement("DELETE FROM playlists WHERE playlist_id = 1")

    today_key = tracker._today_key()
    reads, writes, deletes, egress = tracker._pending[today_key]
    assert reads == 1
    assert writes == 1
    assert deletes == 1
    assert egress >= 512 + 256


def test_flush_defers_in_transaction_and_restores_on_missing_table(
    bare_conn: sqlite3.Connection,
) -> None:
    tracker = FirestoreUsageTracker()
    tracker.record(reads=3, writes=2, deletes=1, egress_bytes=1024)
    today_key = tracker._today_key()

    bare_conn.execute("CREATE TABLE dummy (id INTEGER PRIMARY KEY)")
    bare_conn.execute("INSERT INTO dummy (id) VALUES (1)")
    assert bare_conn.in_transaction is True

    # Defers while in_transaction is True
    tracker.flush(bare_conn)
    assert tracker._pending[today_key] == [3, 2, 1, 1024]

    bare_conn.commit()
    assert bare_conn.in_transaction is False

    # Restores _pending when firestore_usage_counters table is missing
    tracker.flush(bare_conn)
    assert tracker._pending[today_key] == [3, 2, 1, 1024]


def test_flush_restores_on_sqlite_error_and_merges_same_day_bucket(
    conn: sqlite3.Connection,
) -> None:
    tracker = FirestoreUsageTracker()
    today_key = tracker._today_key()
    tracker.record(reads=4, writes=1, deletes=0, egress_bytes=200)

    # Simulate sqlite3.Error during flush via a trigger that raises ABORT
    conn.execute(
        """
        CREATE TRIGGER fail_usage_insert
        BEFORE INSERT ON firestore_usage_counters
        BEGIN
            SELECT RAISE(ABORT, 'simulated sqlite error');
        END;
        """
    )
    conn.commit()

    tracker.flush(conn)
    assert tracker._pending[today_key] == [4, 1, 0, 200]

    # Record more on same day, then verify _restore_pending merges into existing same-day bucket
    tracker.record(reads=1, writes=2, deletes=3, egress_bytes=50)
    tracker._restore_pending({today_key: [10, 20, 30, 40]})
    assert tracker._pending[today_key] == [15, 23, 33, 290]

    # Empty batch is a no-op
    tracker._restore_pending({})
    assert tracker._pending[today_key] == [15, 23, 33, 290]


def test_get_usage_metrics_missing_table_and_pending_buckets(
    bare_conn: sqlite3.Connection,
) -> None:
    tracker = FirestoreUsageTracker()
    today = datetime.now(UTC).date()
    today_key = today.isoformat()
    same_month_other_day = (
        today.replace(day=1) if today.day != 1 else today.replace(day=2)
    ).isoformat()
    prior_month_day = (today.replace(day=1) - timedelta(days=1)).isoformat()

    tracker._pending = {
        today_key: [5, 2, 1, 300],
        same_month_other_day: [7, 8, 9, 400],
        prior_month_day: [11, 12, 13, 500],
    }

    metrics = tracker.get_usage_metrics(bare_conn)
    assert metrics.reads_today == 5
    assert metrics.writes_today == 2
    assert metrics.deletes_today == 1
    assert metrics.egress_bytes_month == 700
    assert metrics.stored_bytes >= 0


def test_get_usage_metrics_table_without_todays_row_and_flushes(
    conn: sqlite3.Connection,
) -> None:
    tracker = FirestoreUsageTracker()
    today = datetime.now(UTC).date()
    same_month_other_day = (
        today.replace(day=1) if today.day != 1 else today.replace(day=2)
    ).isoformat()
    prior_month_day = (today.replace(day=1) - timedelta(days=1)).isoformat()

    conn.execute(
        """
        INSERT INTO firestore_usage_counters (
            metric_date, reads_count, writes_count, deletes_count, egress_bytes, updated_at
        ) VALUES (?, 10, 4, 2, 1000, ?)
        """,
        (same_month_other_day, datetime.now(UTC).isoformat()),
    )
    conn.execute(
        """
        INSERT INTO firestore_usage_counters (
            metric_date, reads_count, writes_count, deletes_count, egress_bytes, updated_at
        ) VALUES (?, 99, 99, 99, 9999, ?)
        """,
        (prior_month_day, datetime.now(UTC).isoformat()),
    )
    conn.commit()

    # No row for today yet, and no pending deltas
    metrics_empty_today = tracker.get_usage_metrics(conn)
    assert metrics_empty_today.reads_today == 0
    assert metrics_empty_today.writes_today == 0
    assert metrics_empty_today.deletes_today == 0
    assert metrics_empty_today.egress_bytes_month == 1000
    assert metrics_empty_today.stored_bytes > 0

    # Now record today's usage and flush via get_usage_metrics
    tracker.record(reads=3, writes=1, deletes=2, egress_bytes=250)
    metrics_with_today = tracker.get_usage_metrics(conn)
    assert metrics_with_today.reads_today == 3
    assert metrics_with_today.writes_today == 1
    assert metrics_with_today.deletes_today == 2
    assert metrics_with_today.egress_bytes_month == 1250
    assert tracker._pending == {}
