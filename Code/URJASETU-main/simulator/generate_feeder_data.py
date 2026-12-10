"""Feeder & Village Data Generator and Database Seeder.

Generates realistic rural power grid data across 15 villages and 20 feeders
with diverse criticality, demand profiles, and historical outage logs.
"""

from datetime import datetime, timedelta
import json
import logging
from pathlib import Path
import random
import sys

# Ensure backend app package is importable
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.database.connection import get_connection, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("simulator")

# 15 Rural Villages
SAMPLE_VILLAGES = [
    {"village_id": "VIL_01", "name": "Kalyanpur", "district": "Vidarbha East", "population": 5200, "has_primary_health_center": 1, "has_water_treatment": 1},
    {"village_id": "VIL_02", "name": "Rampur", "district": "Vidarbha East", "population": 3400, "has_primary_health_center": 1, "has_water_treatment": 0},
    {"village_id": "VIL_03", "name": "Shantipur", "district": "Vidarbha Central", "population": 4800, "has_primary_health_center": 0, "has_water_treatment": 1},
    {"village_id": "VIL_04", "name": "Devgarh", "district": "Vidarbha Central", "population": 2900, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_05", "name": "Sundarpur", "district": "Vidarbha North", "population": 3800, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_06", "name": "Bhimtal", "district": "Vidarbha North", "population": 4100, "has_primary_health_center": 1, "has_water_treatment": 1},
    {"village_id": "VIL_07", "name": "Shivpuri", "district": "Vidarbha West", "population": 3100, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_08", "name": "Gopalganj", "district": "Vidarbha West", "population": 2600, "has_primary_health_center": 0, "has_water_treatment": 1},
    {"village_id": "VIL_09", "name": "Anandnagar", "district": "Vidarbha South", "population": 4600, "has_primary_health_center": 1, "has_water_treatment": 0},
    {"village_id": "VIL_10", "name": "Pratapgarh", "district": "Vidarbha South", "population": 3300, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_11", "name": "Haripur", "district": "Vidarbha East", "population": 2200, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_12", "name": "Mohanpur", "district": "Vidarbha Central", "population": 3700, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_13", "name": "Rajgarh", "district": "Vidarbha North", "population": 4900, "has_primary_health_center": 1, "has_water_treatment": 1},
    {"village_id": "VIL_14", "name": "Fatehpur", "district": "Vidarbha West", "population": 2800, "has_primary_health_center": 0, "has_water_treatment": 0},
    {"village_id": "VIL_15", "name": "Chandpur", "district": "Vidarbha South", "population": 3500, "has_primary_health_center": 0, "has_water_treatment": 1},
]

# 20 Feeders serving essential and non-essential rural loads
SAMPLE_FEEDERS = [
    {
        "feeder_id": "FDR_01",
        "feeder_code": "KLY-HOSP",
        "village_id": "VIL_01",
        "name": "Kalyanpur Sub-District Hospital",
        "feeder_type": "HOSPITAL_EMERGENCY",
        "demand_mw": 1.4,
        "criticality": 0.98,
        "min_supply_mw": 0.9,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_02",
        "feeder_code": "KLY-WTR",
        "village_id": "VIL_01",
        "name": "Kalyanpur Drinking Water Lift Pumping",
        "feeder_type": "DRINKING_WATER",
        "demand_mw": 0.8,
        "criticality": 0.90,
        "min_supply_mw": 0.5,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_03",
        "feeder_code": "KLY-AGR",
        "village_id": "VIL_01",
        "name": "Kalyanpur East Deep Bore Wells",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 1.9,
        "criticality": 0.35,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_04",
        "feeder_code": "RMP-HLT",
        "village_id": "VIL_02",
        "name": "Rampur Primary Health Center & Cold Chain",
        "feeder_type": "HOSPITAL_EMERGENCY",
        "demand_mw": 0.7,
        "criticality": 0.92,
        "min_supply_mw": 0.4,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_05",
        "feeder_code": "RMP-DOM",
        "village_id": "VIL_02",
        "name": "Rampur Domestic Gaothan Feeder",
        "feeder_type": "DOMESTIC_RURAL",
        "demand_mw": 1.3,
        "criticality": 0.50,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_06",
        "feeder_code": "SHT-WTR",
        "village_id": "VIL_03",
        "name": "Shantipur Water Filtration & Distribution",
        "feeder_type": "DRINKING_WATER",
        "demand_mw": 1.1,
        "criticality": 0.88,
        "min_supply_mw": 0.6,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_07",
        "feeder_code": "SHT-COM",
        "village_id": "VIL_03",
        "name": "Shantipur Market & Agro Processing Mills",
        "feeder_type": "COMMERCIAL",
        "demand_mw": 1.5,
        "criticality": 0.42,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_08",
        "feeder_code": "DEV-AGR",
        "village_id": "VIL_04",
        "name": "Devgarh River Lift Irrigation",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 2.2,
        "criticality": 0.32,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_09",
        "feeder_code": "DEV-DOM",
        "village_id": "VIL_04",
        "name": "Devgarh Residential Grid",
        "feeder_type": "DOMESTIC_RURAL",
        "demand_mw": 0.9,
        "criticality": 0.48,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_10",
        "feeder_code": "SND-AGR",
        "village_id": "VIL_05",
        "name": "Sundarpur Cotton Belt Tube Wells",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 1.7,
        "criticality": 0.38,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_11",
        "feeder_code": "BHM-HOSP",
        "village_id": "VIL_06",
        "name": "Bhimtal Rural Clinic & Oxygen Storage",
        "feeder_type": "HOSPITAL_EMERGENCY",
        "demand_mw": 0.8,
        "criticality": 0.94,
        "min_supply_mw": 0.5,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_12",
        "feeder_code": "BHM-DOM",
        "village_id": "VIL_06",
        "name": "Bhimtal Gaothan Domestic Network",
        "feeder_type": "DOMESTIC_RURAL",
        "demand_mw": 1.2,
        "criticality": 0.51,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_13",
        "feeder_code": "SHV-AGR",
        "village_id": "VIL_07",
        "name": "Shivpuri Canal Lift Feeder",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 2.0,
        "criticality": 0.30,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_14",
        "feeder_code": "GPL-WTR",
        "village_id": "VIL_08",
        "name": "Gopalganj Potable Water Scheme",
        "feeder_type": "DRINKING_WATER",
        "demand_mw": 0.6,
        "criticality": 0.86,
        "min_supply_mw": 0.4,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_15",
        "feeder_code": "AND-HLT",
        "village_id": "VIL_09",
        "name": "Anandnagar Trauma & Maternity Center",
        "feeder_type": "HOSPITAL_EMERGENCY",
        "demand_mw": 1.0,
        "criticality": 0.96,
        "min_supply_mw": 0.6,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_16",
        "feeder_code": "PRT-AGR",
        "village_id": "VIL_10",
        "name": "Pratapgarh Soybean Belt Irrigation",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 1.6,
        "criticality": 0.36,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_17",
        "feeder_code": "HAR-DOM",
        "village_id": "VIL_11",
        "name": "Haripur Hamlet Electrification",
        "feeder_type": "DOMESTIC_RURAL",
        "demand_mw": 0.7,
        "criticality": 0.46,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_18",
        "feeder_code": "MHN-AGR",
        "village_id": "VIL_12",
        "name": "Mohanpur Minor Irrigation Lift",
        "feeder_type": "AGRICULTURAL_PUMP",
        "demand_mw": 1.8,
        "criticality": 0.34,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
    {
        "feeder_id": "FDR_19",
        "feeder_code": "RAJ-WTR",
        "village_id": "VIL_13",
        "name": "Rajgarh Over-head Reservoir Pumps",
        "feeder_type": "DRINKING_WATER",
        "demand_mw": 0.9,
        "criticality": 0.87,
        "min_supply_mw": 0.5,
        "status": "ONLINE",
        "is_critical": 1,
    },
    {
        "feeder_id": "FDR_20",
        "feeder_code": "CND-DOM",
        "village_id": "VIL_15",
        "name": "Chandpur Rural Domestic Lines",
        "feeder_type": "DOMESTIC_RURAL",
        "demand_mw": 1.1,
        "criticality": 0.49,
        "min_supply_mw": 0.0,
        "status": "ONLINE",
        "is_critical": 0,
    },
]


def generate_outage_history(feeders, days=14):
    """Generates synthetic historical outage records to simulate village burden.

    Some feeders have suffered high outage minutes (e.g. 500+ mins), while others
    have low outage minutes (e.g. 60-120 mins). This creates a realistic fairness
    challenge for the optimization model.
    """
    records = []
    base_time = datetime.now() - timedelta(days=days)

    # Specific burden profiles:
    # High burden villages (e.g. FDR_08, FDR_13, FDR_16) were frequently shed under naive rotation
    burden_profiles = {
        "FDR_01": {"count": 1, "avg_dur": 45},   # Hospital rarely shed
        "FDR_02": {"count": 2, "avg_dur": 60},   # Water rarely shed
        "FDR_03": {"count": 8, "avg_dur": 180},  # Agrarian heavily shed
        "FDR_04": {"count": 1, "avg_dur": 40},
        "FDR_05": {"count": 5, "avg_dur": 120},
        "FDR_06": {"count": 2, "avg_dur": 60},
        "FDR_07": {"count": 7, "avg_dur": 150},
        "FDR_08": {"count": 12, "avg_dur": 210}, # Devgarh heavily shed in past!
        "FDR_09": {"count": 6, "avg_dur": 120},
        "FDR_10": {"count": 8, "avg_dur": 160},
        "FDR_11": {"count": 1, "avg_dur": 30},
        "FDR_12": {"count": 5, "avg_dur": 110},
        "FDR_13": {"count": 14, "avg_dur": 220}, # Shivpuri heavily shed!
        "FDR_14": {"count": 2, "avg_dur": 55},
        "FDR_15": {"count": 0, "avg_dur": 0},
        "FDR_16": {"count": 11, "avg_dur": 190}, # Pratapgarh heavily shed!
        "FDR_17": {"count": 6, "avg_dur": 115},
        "FDR_18": {"count": 9, "avg_dur": 170},
        "FDR_19": {"count": 2, "avg_dur": 50},
        "FDR_20": {"count": 4, "avg_dur": 100},
    }

    for f in feeders:
        f_id = f["feeder_id"]
        profile = burden_profiles.get(f_id, {"count": 4, "avg_dur": 120})
        count = profile["count"]
        avg_dur = profile["avg_dur"]

        for i in range(count):
            day_offset = random.uniform(0.5, days - 0.2)
            outage_start = base_time + timedelta(days=day_offset)
            duration = max(20, int(random.gauss(avg_dur, avg_dur * 0.2)))
            outage_end = outage_start + timedelta(minutes=duration)

            records.append({
                "feeder_id": f_id,
                "start_time": outage_start.strftime("%Y-%m-%d %H:%M:%S"),
                "end_time": outage_end.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_minutes": duration,
                "reason": "ROTATIONAL_LOAD_SHEDDING",
                "interruption_count": 1,
            })

    return records


def seed_database():
    """Initializes schema and seeds realistic test dataset."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    logger.info("Seeding villages...")
    # Clear existing data to allow clean re-seeding
    cursor.execute("DELETE FROM audit_logs")
    cursor.execute("DELETE FROM feeder_allocations")
    cursor.execute("DELETE FROM allocation_results")
    cursor.execute("DELETE FROM outage_history")
    cursor.execute("DELETE FROM supply_readings")
    cursor.execute("DELETE FROM feeders")
    cursor.execute("DELETE FROM villages")

    for v in SAMPLE_VILLAGES:
        cursor.execute(
            """
            INSERT INTO villages (village_id, name, district, population, has_primary_health_center, has_water_treatment)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (v["village_id"], v["name"], v["district"], v["population"], v["has_primary_health_center"], v["has_water_treatment"])
        )

    logger.info(f"Seeded {len(SAMPLE_VILLAGES)} villages.")

    total_demand = sum(f["demand_mw"] for f in SAMPLE_FEEDERS)
    logger.info(f"Seeding {len(SAMPLE_FEEDERS)} feeders (Total Peak Demand: {total_demand:.2f} MW)...")

    for f in SAMPLE_FEEDERS:
        cursor.execute(
            """
            INSERT INTO feeders (feeder_id, feeder_code, village_id, name, feeder_type, demand_mw, criticality, min_supply_mw, status, is_critical)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f["feeder_id"],
                f["feeder_code"],
                f["village_id"],
                f["name"],
                f["feeder_type"],
                f["demand_mw"],
                f["criticality"],
                f["min_supply_mw"],
                f["status"],
                f["is_critical"],
            )
        )

    logger.info("Generating and seeding outage history records...")
    outages = generate_outage_history(SAMPLE_FEEDERS)
    for o in outages:
        cursor.execute(
            """
            INSERT INTO outage_history (feeder_id, start_time, end_time, duration_minutes, reason, interruption_count)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (o["feeder_id"], o["start_time"], o["end_time"], o["duration_minutes"], o["reason"], o["interruption_count"])
        )

    logger.info(f"Seeded {len(outages)} outage history events.")

    # Create baseline supply reading (e.g. 15.0 MW available vs 25.0 MW total demand = 10.0 MW shortage)
    available_supply = 15.0
    shortage = max(0.0, total_demand - available_supply)
    cursor.execute(
        """
        INSERT INTO supply_readings (available_supply_mw, total_demand_mw, shortage_mw, drought_index, grid_frequency_hz)
        VALUES (?, ?, ?, ?, ?)
        """,
        (available_supply, total_demand, shortage, 0.65, 49.85)
    )

    conn.commit()
    conn.close()

    # Save reference JSON files for easy client inspection and testing
    data_dir = CURRENT_DIR / "sample_data"
    data_dir.mkdir(exist_ok=True)
    with open(data_dir / "villages.json", "w", encoding="utf-8") as f:
        json.dump(SAMPLE_VILLAGES, f, indent=2)
    with open(data_dir / "feeders.json", "w", encoding="utf-8") as f:
        json.dump(SAMPLE_FEEDERS, f, indent=2)

    logger.info(f"Phase 1 Seeding Complete! Reference data saved in {data_dir}")


if __name__ == "__main__":
    seed_database()
