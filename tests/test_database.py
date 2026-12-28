"""Tests for SQLite StatsDatabase persistence, aggregation, and CSV export."""

from pathlib import Path

from netspeed.database import StatsDatabase


def test_database_record_flush_and_queries(tmp_path: Path) -> None:
    db_file = tmp_path / "stats.db"
    db = StatsDatabase(db_path=db_file)

    db.record_sample(1_000_000, 250_000, 500_000.0, 125_000.0, flush_interval_sec=0.0)
    db.record_sample(500_000, 50_000, 800_000.0, 50_000.0, flush_interval_sec=0.0)
    db.close()

    # Re-open from disk to verify persistence across restarts
    db2 = StatsDatabase(db_path=db_file)
    total = db2.get_total_usage()
    today = db2.get_today_usage()
    week = db2.get_weekly_usage()
    month = db2.get_monthly_usage()

    assert total.download_bytes == 1_500_000
    assert total.upload_bytes == 300_000
    assert today.download_bytes == 1_500_000
    assert week.total_bytes == 1_800_000
    assert month.total_bytes == 1_800_000

    hourly = db2.get_hourly_series(24)
    daily = db2.get_daily_series(14)
    weekly = db2.get_weekly_series(8)
    monthly = db2.get_monthly_series(12)

    assert len(hourly) == 24
    assert len(daily) == 14
    assert len(weekly) == 8
    assert len(monthly) == 12
    assert sum(b.download_bytes for b in hourly) == 1_500_000
    assert sum(b.upload_bytes for b in daily) == 300_000

    csv_path = tmp_path / "export.csv"
    rows = db2.export_csv(csv_path, daily)
    assert rows == 14
    assert csv_path.exists()
    content = csv_path.read_text(encoding="utf-8")
    assert "1500000" in content

    # Verify 30-day retention pruning removes old records
    with db2._lock:
        db2._conn.execute(
            "INSERT INTO hourly_usage (hour_key, date_key, download_bytes, upload_bytes) VALUES ('2020-01-01 00:00', '2020-01-01', 999, 999);"
        )
        db2._conn.commit()
    deleted = db2.prune_old_records(retention_days=30)
    assert deleted == 1

    # Verify full reset clear_all
    db2.clear_all()
    assert db2.get_total_usage().total_bytes == 0
    db2.close()
