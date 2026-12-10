import os
import sqlite3
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("rural_power.db")

DB_TYPE = os.getenv("DB_TYPE", "sqlite").lower()
DB_FILE = os.getenv("DB_FILE", "rural_power.db")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "rural_power_optimizer")

# Project root path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"
SQLITE_DB_PATH = ROOT_DIR / DB_FILE


def dict_factory(cursor, row):
    fields = [column[0] for column in cursor.description]
    return {key: value for key, value in zip(fields, row)}


def get_sqlite_connection():
    conn = sqlite3.connect(str(SQLITE_DB_PATH))
    conn.row_factory = dict_factory
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_mysql_connection():
    import pymysql
    import pymysql.cursors

    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def get_connection():
    """Returns an active database connection.

    Defaults to SQLite if MySQL is unavailable or DB_TYPE=sqlite.
    """
    if DB_TYPE == "mysql":
        try:
            return get_mysql_connection()
        except Exception as e:
            logger.warning(f"MySQL connection failed ({e}). Falling back to SQLite.")

    return get_sqlite_connection()


def _ensure_sqlite_columns(conn: sqlite3.Connection) -> None:
    """Adds new MILP/dataset columns to existing SQLite databases without data loss."""
    migrations = {
        "villages": [
            ("taluka", "TEXT DEFAULT ''"),
            ("outage_debt_mwh", "REAL NOT NULL DEFAULT 0.0"),
        ],
        "feeders": [
            ("priority_tier", "INTEGER NOT NULL DEFAULT 3"),
            ("smart_meter_limiting", "INTEGER NOT NULL DEFAULT 0"),
            ("min_on_slots", "INTEGER NOT NULL DEFAULT 2"),
            ("min_off_slots", "INTEGER NOT NULL DEFAULT 1"),
            ("max_toggles_per_day", "INTEGER NOT NULL DEFAULT 4"),
            ("irrigation_start_hour", "INTEGER NULL"),
            ("irrigation_end_hour", "INTEGER NULL"),
            ("prev_on", "INTEGER NOT NULL DEFAULT 1"),
            ("consecutive_slots_in_state", "INTEGER NOT NULL DEFAULT 2"),
            ("toggles_used_today", "INTEGER NOT NULL DEFAULT 0"),
        ],
        "supply_readings": [
            ("supply_uncertainty_mw", "REAL NOT NULL DEFAULT 0.0"),
        ],
        "outage_history": [
            ("unserved_mwh", "REAL NOT NULL DEFAULT 0.0"),
        ],
    }
    cursor = conn.cursor()
    for table, cols in migrations.items():
        cursor.execute(f"PRAGMA table_info({table})")
        existing = {row["name"] for row in cursor.fetchall()}
        for col_name, col_def in cols:
            if col_name not in existing:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
    conn.commit()


def init_db():
    """Initializes the database schema."""
    conn = get_connection()
    is_sqlite = isinstance(conn, sqlite3.Connection)

    # Prepare SQLite-compatible DDL if using SQLite
    if is_sqlite:
        sqlite_schema = """
        CREATE TABLE IF NOT EXISTS villages (
            village_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            district TEXT NOT NULL,
            taluka TEXT DEFAULT '',
            population INTEGER NOT NULL,
            has_primary_health_center INTEGER DEFAULT 0,
            has_water_treatment INTEGER DEFAULT 0,
            outage_debt_mwh REAL NOT NULL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS feeders (
            feeder_id TEXT PRIMARY KEY,
            feeder_code TEXT UNIQUE NOT NULL,
            village_id TEXT NOT NULL,
            name TEXT NOT NULL,
            feeder_type TEXT NOT NULL,
            demand_mw REAL NOT NULL,
            criticality REAL NOT NULL DEFAULT 0.5,
            min_supply_mw REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'ONLINE',
            is_critical INTEGER DEFAULT 0,
            priority_tier INTEGER NOT NULL DEFAULT 3,
            smart_meter_limiting INTEGER NOT NULL DEFAULT 0,
            min_on_slots INTEGER NOT NULL DEFAULT 2,
            min_off_slots INTEGER NOT NULL DEFAULT 1,
            max_toggles_per_day INTEGER NOT NULL DEFAULT 4,
            irrigation_start_hour INTEGER NULL,
            irrigation_end_hour INTEGER NULL,
            prev_on INTEGER NOT NULL DEFAULT 1,
            consecutive_slots_in_state INTEGER NOT NULL DEFAULT 2,
            toggles_used_today INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (village_id) REFERENCES villages(village_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS supply_readings (
            reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            available_supply_mw REAL NOT NULL,
            total_demand_mw REAL NOT NULL,
            shortage_mw REAL NOT NULL,
            drought_index REAL DEFAULT 0.0,
            grid_frequency_hz REAL DEFAULT 50.0,
            supply_uncertainty_mw REAL NOT NULL DEFAULT 0.0
        );

        CREATE TABLE IF NOT EXISTS outage_history (
            outage_id INTEGER PRIMARY KEY AUTOINCREMENT,
            feeder_id TEXT NOT NULL,
            start_time TIMESTAMP NOT NULL,
            end_time TIMESTAMP NULL,
            duration_minutes INTEGER NOT NULL DEFAULT 0,
            reason TEXT NOT NULL DEFAULT 'LOAD_SHEDDING',
            interruption_count INTEGER NOT NULL DEFAULT 1,
            unserved_mwh REAL NOT NULL DEFAULT 0.0,
            FOREIGN KEY (feeder_id) REFERENCES feeders(feeder_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS allocation_results (
            result_id TEXT PRIMARY KEY,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            available_supply_mw REAL NOT NULL,
            total_demand_mw REAL NOT NULL,
            shortage_mw REAL NOT NULL,
            unserved_mw REAL NOT NULL,
            fairness_index REAL NOT NULL,
            critical_protected_count INTEGER NOT NULL,
            critical_at_risk_count INTEGER NOT NULL,
            approval_status TEXT DEFAULT 'PENDING',
            operator_notes TEXT NULL,
            algorithm_used TEXT DEFAULT 'SCIPY_HIGHS_MILP'
        );

        CREATE TABLE IF NOT EXISTS feeder_allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            result_id TEXT NOT NULL,
            feeder_id TEXT NOT NULL,
            requested_mw REAL NOT NULL,
            allocated_mw REAL NOT NULL,
            curtailed_mw REAL NOT NULL,
            is_shed INTEGER DEFAULT 0,
            priority_score REAL NOT NULL,
            fairness_penalty REAL DEFAULT 0.0,
            decision_reason TEXT NOT NULL,
            FOREIGN KEY (result_id) REFERENCES allocation_results(result_id) ON DELETE CASCADE,
            FOREIGN KEY (feeder_id) REFERENCES feeders(feeder_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            result_id TEXT NULL,
            action TEXT NOT NULL,
            operator_name TEXT NOT NULL,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        cursor = conn.cursor()
        cursor.executescript(sqlite_schema)
        _ensure_sqlite_columns(conn)
        conn.commit()
        conn.close()
        logger.info(f"SQLite database initialized at {SQLITE_DB_PATH}")
    else:
        # MySQL schema execution
        if SCHEMA_PATH.exists():
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                ddl = f.read()
            with conn.cursor() as cursor:
                for statement in ddl.split(";"):
                    stmt = statement.strip()
                    if stmt:
                        cursor.execute(stmt)
        conn.close()
        logger.info("MySQL database initialized successfully.")
