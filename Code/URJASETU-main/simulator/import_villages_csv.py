"""Import villages.csv and build calibrated rural distribution feeders in SQLite.

Reads real Sangli district village metadata (population, taluka, health center,
water treatment, and outage_debt_mwh) and generates realistic 11kV feeders and
historical outage logs for Hybrid MILP optimization.
"""

import argparse
import csv
from datetime import datetime, timedelta
import logging
from pathlib import Path
import random
import sys
from typing import Any, Dict, List, Tuple

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.database.connection import get_connection, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("import_villages")


def _parse_bool(val: Any) -> int:
    return 1 if str(val).strip().lower() in ("true", "1", "yes") else 0


def load_villages_from_csv(csv_path: Path) -> List[Dict[str, Any]]:
    villages: List[Dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            villages.append({
                "village_id": row["village_id"].strip(),
                "name": row["name"].strip(),
                "district": row["district"].strip(),
                "taluka": row.get("taluka", "").strip(),
                "population": int(row["population"]),
                "has_primary_health_center": _parse_bool(row["has_primary_health_center"]),
                "has_water_treatment": _parse_bool(row["has_water_treatment"]),
                "outage_debt_mwh": float(row.get("outage_debt_mwh", 0.0) or 0.0),
            })
    return villages


def build_calibrated_feeders(
    villages: List[Dict[str, Any]],
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Generates calibrated feeders and outage history from village records."""
    rng = random.Random(seed)
    feeders: List[Dict[str, Any]] = []
    outages: List[Dict[str, Any]] = []
    now = datetime.now()
    f_idx = 1

    for v in villages:
        vid = v["village_id"]
        vname = v["name"]
        pop = v["population"]
        debt_mwh = v["outage_debt_mwh"]
        prefix = vid.split("-")[-1]  # e.g., 0001

        village_feeders: List[Dict[str, Any]] = []

        # 1. Critical PHC / Hospital Feeder (never throttled)
        if v["has_primary_health_center"]:
            dem = round(max(0.15, min(0.85, 0.12 + pop * 0.00004)), 3)
            village_feeders.append({
                "feeder_id": f"FDR_{f_idx:04d}",
                "feeder_code": f"{prefix}-PHC",
                "village_id": vid,
                "name": f"{vname} Primary Health Center",
                "feeder_type": "HOSPITAL_EMERGENCY",
                "demand_mw": dem,
                "criticality": 0.96,
                "min_supply_mw": dem,
                "status": "ONLINE",
                "is_critical": 1,
                "priority_tier": 1,
                "smart_meter_limiting": 0,
                "min_on_slots": 4,
                "min_off_slots": 1,
                "max_toggles_per_day": 2,
                "irrigation_start_hour": None,
                "irrigation_end_hour": None,
                "prev_on": 1,
                "consecutive_slots_in_state": 4,
                "toggles_used_today": 0,
            })
            f_idx += 1

        # 2. Critical Drinking Water Lift Feeder (never throttled)
        if v["has_water_treatment"]:
            dem = round(max(0.12, min(0.75, 0.10 + pop * 0.000035)), 3)
            village_feeders.append({
                "feeder_id": f"FDR_{f_idx:04d}",
                "feeder_code": f"{prefix}-WTR",
                "village_id": vid,
                "name": f"{vname} Drinking Water Scheme",
                "feeder_type": "DRINKING_WATER",
                "demand_mw": dem,
                "criticality": 0.90,
                "min_supply_mw": dem,
                "status": "ONLINE",
                "is_critical": 1,
                "priority_tier": 1,
                "smart_meter_limiting": 0,
                "min_on_slots": 3,
                "min_off_slots": 1,
                "max_toggles_per_day": 3,
                "irrigation_start_hour": None,
                "irrigation_end_hour": None,
                "prev_on": 1,
                "consecutive_slots_in_state": 3,
                "toggles_used_today": 0,
            })
            f_idx += 1

        # 3. Domestic Gaothan Feeder (smart-meter limiting enabled on larger villages >= 2500)
        dom_dem = round(max(0.08, min(3.20, pop * 0.00018)), 3)
        has_smart_meter = 1 if pop >= 2500 else 0
        dom_min = round(dom_dem * 0.40, 3) if has_smart_meter else 0.0
        village_feeders.append({
            "feeder_id": f"FDR_{f_idx:04d}",
            "feeder_code": f"{prefix}-DOM",
            "village_id": vid,
            "name": f"{vname} Domestic Gaothan",
            "feeder_type": "DOMESTIC_RURAL",
            "demand_mw": dom_dem,
            "criticality": round(min(0.65, 0.45 + pop / 50000.0), 3),
            "min_supply_mw": dom_min,
            "status": "ONLINE",
            "is_critical": 0,
            "priority_tier": 2,
            "smart_meter_limiting": has_smart_meter,
            "min_on_slots": 2,
            "min_off_slots": 1,
            "max_toggles_per_day": 4,
            "irrigation_start_hour": None,
            "irrigation_end_hour": None,
            "prev_on": 1,
            "consecutive_slots_in_state": 2,
            "toggles_used_today": 0,
        })
        f_idx += 1

        # 4. Agricultural Pump Feeder (for agrarian villages pop >= 1200)
        if pop >= 1200:
            agri_dem = round(max(0.20, min(2.40, 0.18 + pop * 0.00014)), 3)
            village_feeders.append({
                "feeder_id": f"FDR_{f_idx:04d}",
                "feeder_code": f"{prefix}-AGR",
                "village_id": vid,
                "name": f"{vname} Agricultural Pumps",
                "feeder_type": "AGRICULTURAL_PUMP",
                "demand_mw": agri_dem,
                "criticality": 0.34,
                "min_supply_mw": 0.0,
                "status": "ONLINE",
                "is_critical": 0,
                "priority_tier": 4,
                "smart_meter_limiting": 0,
                "min_on_slots": 2,
                "min_off_slots": 2,
                "max_toggles_per_day": 4,
                "irrigation_start_hour": 5,
                "irrigation_end_hour": 9,
                "prev_on": 1 if rng.random() > 0.3 else 0,
                "consecutive_slots_in_state": 2,
                "toggles_used_today": 0,
            })
            f_idx += 1

        # 5. Commercial / Market Feeder (larger market centers pop >= 4500)
        if pop >= 4500:
            com_dem = round(max(0.25, min(1.80, 0.20 + pop * 0.00008)), 3)
            com_smart = 1 if pop >= 7000 else 0
            village_feeders.append({
                "feeder_id": f"FDR_{f_idx:04d}",
                "feeder_code": f"{prefix}-COM",
                "village_id": vid,
                "name": f"{vname} Agro-Commercial Hub",
                "feeder_type": "COMMERCIAL",
                "demand_mw": com_dem,
                "criticality": 0.44,
                "min_supply_mw": round(com_dem * 0.50, 3) if com_smart else 0.0,
                "status": "ONLINE",
                "is_critical": 0,
                "priority_tier": 3,
                "smart_meter_limiting": com_smart,
                "min_on_slots": 2,
                "min_off_slots": 1,
                "max_toggles_per_day": 4,
                "irrigation_start_hour": None,
                "irrigation_end_hour": None,
                "prev_on": 1,
                "consecutive_slots_in_state": 2,
                "toggles_used_today": 0,
            })
            f_idx += 1

        feeders.extend(village_feeders)

        # Calibrate outage_history on non-critical feeders using village outage_debt_mwh
        non_crit = [f for f in village_feeders if not f["is_critical"]]
        if debt_mwh > 0.01 and non_crit:
            per_feeder_mwh = debt_mwh / len(non_crit)
            for fd in non_crit:
                total_mins = max(15, min(960, int(round((per_feeder_mwh / max(0.05, fd["demand_mw"])) * 60))))
                events = max(1, min(6, total_mins // 60))
                dur_each = max(10, total_mins // events)
                for ev in range(events):
                    start_dt = now - timedelta(days=rng.uniform(0.5, 13.5))
                    end_dt = start_dt + timedelta(minutes=dur_each)
                    outages.append({
                        "feeder_id": fd["feeder_id"],
                        "start_time": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        "end_time": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration_minutes": dur_each,
                        "reason": "HISTORICAL_DROUGHT_ROTATION",
                        "interruption_count": 1,
                        "unserved_mwh": round(per_feeder_mwh / events, 5),
                    })

    return feeders, outages


def import_csv_to_db(csv_path: Path) -> Dict[str, Any]:
    init_db()
    villages = load_villages_from_csv(csv_path)
    feeders, outages = build_calibrated_feeders(villages)

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM audit_logs")
    cursor.execute("DELETE FROM feeder_allocations")
    cursor.execute("DELETE FROM allocation_results")
    cursor.execute("DELETE FROM outage_history")
    cursor.execute("DELETE FROM supply_readings")
    cursor.execute("DELETE FROM feeders")
    cursor.execute("DELETE FROM villages")

    cursor.executemany(
        """
        INSERT INTO villages
        (village_id, name, district, taluka, population, has_primary_health_center, has_water_treatment, outage_debt_mwh)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                v["village_id"],
                v["name"],
                v["district"],
                v["taluka"],
                v["population"],
                v["has_primary_health_center"],
                v["has_water_treatment"],
                v["outage_debt_mwh"],
            )
            for v in villages
        ],
    )

    cursor.executemany(
        """
        INSERT INTO feeders
        (feeder_id, feeder_code, village_id, name, feeder_type, demand_mw, criticality, min_supply_mw,
         status, is_critical, priority_tier, smart_meter_limiting, min_on_slots, min_off_slots,
         max_toggles_per_day, irrigation_start_hour, irrigation_end_hour,
         prev_on, consecutive_slots_in_state, toggles_used_today)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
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
                fd["priority_tier"],
                fd["smart_meter_limiting"],
                fd["min_on_slots"],
                fd["min_off_slots"],
                fd["max_toggles_per_day"],
                fd["irrigation_start_hour"],
                fd["irrigation_end_hour"],
                fd["prev_on"],
                fd["consecutive_slots_in_state"],
                fd["toggles_used_today"],
            )
            for fd in feeders
        ],
    )

    cursor.executemany(
        """
        INSERT INTO outage_history
        (feeder_id, start_time, end_time, duration_minutes, reason, interruption_count, unserved_mwh)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                o["feeder_id"],
                o["start_time"],
                o["end_time"],
                o["duration_minutes"],
                o["reason"],
                o["interruption_count"],
                o["unserved_mwh"],
            )
            for o in outages
        ],
    )

    total_demand = round(sum(f["demand_mw"] for f in feeders), 2)
    available_supply = round(total_demand * 0.62, 2)
    shortage = round(max(0.0, total_demand - available_supply), 2)
    uncertainty = round(total_demand * 0.05, 2)

    cursor.execute(
        """
        INSERT INTO supply_readings
        (available_supply_mw, total_demand_mw, shortage_mw, drought_index, grid_frequency_hz, supply_uncertainty_mw)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (available_supply, total_demand, shortage, 0.72, 49.82, uncertainty),
    )

    conn.commit()
    conn.close()

    summary = {
        "villages_imported": len(villages),
        "feeders_generated": len(feeders),
        "critical_feeders": sum(1 for f in feeders if f["is_critical"]),
        "smart_meter_feeders": sum(1 for f in feeders if f["smart_meter_limiting"]),
        "outage_records": len(outages),
        "total_demand_mw": total_demand,
        "initial_supply_mw": available_supply,
    }
    logger.info(f"Import complete: {summary}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import villages.csv into UrjaSetu SQLite DB.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=PROJECT_ROOT / "villages.csv",
        help="Path to villages.csv",
    )
    args = parser.parse_args()
    import_csv_to_db(args.csv)
