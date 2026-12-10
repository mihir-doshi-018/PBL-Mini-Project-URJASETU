import json
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

import app.database.connection as db_conn
from app.main import app


def _seed_test_db(conn):
    villages_path = PROJECT_ROOT / "simulator" / "sample_data" / "villages.json"
    feeders_path = PROJECT_ROOT / "simulator" / "sample_data" / "feeders.json"

    with open(villages_path, "r", encoding="utf-8") as f:
        villages = json.load(f)
    with open(feeders_path, "r", encoding="utf-8") as f:
        feeders = json.load(f)

    cursor = conn.cursor()
    for v in villages:
        cursor.execute(
            """
            INSERT INTO villages (village_id, name, district, population, has_primary_health_center, has_water_treatment)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                v["village_id"],
                v["name"],
                v["district"],
                v["population"],
                v["has_primary_health_center"],
                v["has_water_treatment"],
            ),
        )

    for fd in feeders:
        cursor.execute(
            """
            INSERT INTO feeders
            (feeder_id, feeder_code, village_id, name, feeder_type, demand_mw, criticality, min_supply_mw, status, is_critical)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fd["feeder_id"],
                fd["feeder_code"],
                fd["village_id"],
                fd["name"],
                fd["feeder_type"],
                fd["demand_mw"],
                fd["criticality"],
                fd["min_supply_mw"],
                fd["status"],
                fd["is_critical"],
            ),
        )

    total_demand = sum(float(fd["demand_mw"]) for fd in feeders)
    cursor.execute(
        """
        INSERT INTO supply_readings (available_supply_mw, total_demand_mw, shortage_mw, drought_index, grid_frequency_hz)
        VALUES (?, ?, ?, ?, ?)
        """,
        (15.0, total_demand, max(0.0, total_demand - 15.0), 0.65, 49.85),
    )
    conn.commit()


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provides a fresh, isolated SQLite database per test without touching rural_power.db."""
    test_db_path = tmp_path / "test_rural_power.db"
    monkeypatch.setattr(db_conn, "DB_TYPE", "sqlite")
    monkeypatch.setattr(db_conn, "SQLITE_DB_PATH", test_db_path)

    db_conn.init_db()
    conn = db_conn.get_connection()
    _seed_test_db(conn)
    conn.close()
    return test_db_path


@pytest.fixture()
def client(isolated_db):
    """FastAPI TestClient backed by the isolated test database."""
    with TestClient(app) as test_client:
        yield test_client
