import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from .connection import get_connection
from ..services.fairness import evaluate_fairness_metrics
from ..optimizer.solver import compute_is_shed


class FeederRepository:
    @staticmethod
    def get_all(taluka: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        base_query = """
            SELECT
                f.feeder_id, f.feeder_code, f.village_id, f.name, f.feeder_type,
                f.demand_mw, f.criticality, f.min_supply_mw, f.status, f.is_critical,
                f.priority_tier, f.smart_meter_limiting,
                f.min_on_slots, f.min_off_slots, f.max_toggles_per_day,
                f.irrigation_start_hour, f.irrigation_end_hour,
                f.prev_on, f.consecutive_slots_in_state, f.toggles_used_today,
                v.name AS village_name, v.district, v.taluka, v.population,
                v.has_primary_health_center, v.has_water_treatment,
                v.outage_debt_mwh,
                COALESCE(SUM(o.duration_minutes), 0) AS total_outage_minutes,
                COUNT(o.outage_id) AS total_outage_count
            FROM feeders f
            JOIN villages v ON f.village_id = v.village_id
            LEFT JOIN outage_history o ON f.feeder_id = o.feeder_id
        """
        if taluka and taluka.upper() != "ALL":
            cursor.execute(
                base_query + " WHERE v.taluka = ? GROUP BY f.feeder_id ORDER BY f.priority_tier ASC, f.criticality DESC, f.feeder_id ASC",
                (taluka,),
            )
        else:
            cursor.execute(
                base_query + " GROUP BY f.feeder_id ORDER BY f.priority_tier ASC, f.criticality DESC, f.feeder_id ASC"
            )
        rows = cursor.fetchall()
        conn.close()
        return rows

    @staticmethod
    def get_by_id(feeder_id: str) -> Optional[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                f.*, v.name AS village_name, v.district, v.taluka, v.population,
                v.has_primary_health_center, v.has_water_treatment, v.outage_debt_mwh
            FROM feeders f
            JOIN villages v ON f.village_id = v.village_id
            WHERE f.feeder_id = ?
            """,
            (feeder_id,)
        )
        row = cursor.fetchone()
        conn.close()
        return row

    @staticmethod
    def update_status(feeder_id: str, status: str) -> bool:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE feeders SET status = ? WHERE feeder_id = ?", (status, feeder_id))
        conn.commit()
        updated = cursor.rowcount > 0
        conn.close()
        return updated

    @staticmethod
    def update_switching_states(feeder_allocations: List[Dict[str, Any]]) -> None:
        """Persists switching state (prev_on, consecutive slots, daily toggles) after a dispatch run."""
        conn = get_connection()
        cursor = conn.cursor()
        for fa in feeder_allocations:
            fid = fa["feeder_id"]
            is_on_now = 0 if fa.get("is_shed", False) else 1
            cursor.execute(
                "SELECT prev_on, consecutive_slots_in_state, toggles_used_today FROM feeders WHERE feeder_id = ?",
                (fid,),
            )
            row = cursor.fetchone()
            if not row:
                continue
            prev_on = int(row.get("prev_on", 1))
            consec = int(row.get("consecutive_slots_in_state", 1))
            toggles = int(row.get("toggles_used_today", 0))
            if is_on_now == prev_on:
                new_consec = consec + 1
                new_toggles = toggles
            else:
                new_consec = 1
                new_toggles = toggles + 1
            new_status = "SHED" if not is_on_now else ("PARTIAL" if fa.get("curtailed_mw", 0) > 1e-6 else "ONLINE")
            cursor.execute(
                """
                UPDATE feeders
                SET prev_on = ?, consecutive_slots_in_state = ?, toggles_used_today = ?, status = ?
                WHERE feeder_id = ?
                """,
                (is_on_now, new_consec, new_toggles, new_status, fid),
            )
        conn.commit()
        conn.close()


class VillageRepository:
    @staticmethod
    def get_all(taluka: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        if taluka and taluka.upper() != "ALL":
            cursor.execute("SELECT * FROM villages WHERE taluka = ? ORDER BY population DESC", (taluka,))
        else:
            cursor.execute("SELECT * FROM villages ORDER BY population DESC")
        rows = cursor.fetchall()
        conn.close()
        return rows

    @staticmethod
    def get_talukas() -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                taluka,
                COUNT(*) AS village_count,
                SUM(population) AS total_population,
                SUM(outage_debt_mwh) AS total_outage_debt_mwh
            FROM villages
            WHERE taluka IS NOT NULL AND taluka != ''
            GROUP BY taluka
            ORDER BY taluka ASC
            """
        )
        rows = cursor.fetchall()
        conn.close()
        return rows


class OutageRepository:
    @staticmethod
    def get_history(limit: int = 100, feeder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        if feeder_id:
            cursor.execute(
                """
                SELECT o.*, f.name AS feeder_name, f.feeder_type, v.name AS village_name
                FROM outage_history o
                JOIN feeders f ON o.feeder_id = f.feeder_id
                JOIN villages v ON f.village_id = v.village_id
                WHERE o.feeder_id = ?
                ORDER BY o.start_time DESC
                LIMIT ?
                """,
                (feeder_id, limit)
            )
        else:
            cursor.execute(
                """
                SELECT o.*, f.name AS feeder_name, f.feeder_type, v.name AS village_name
                FROM outage_history o
                JOIN feeders f ON o.feeder_id = f.feeder_id
                JOIN villages v ON f.village_id = v.village_id
                ORDER BY o.start_time DESC
                LIMIT ?
                """,
                (limit,)
            )
        rows = cursor.fetchall()
        conn.close()
        return rows

    @staticmethod
    def get_feeder_burden_summary() -> Dict[str, Dict[str, Any]]:
        """Calculates accumulated outage minutes and count per feeder."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT 
                feeder_id, 
                COALESCE(SUM(duration_minutes), 0) AS total_outage_minutes,
                COUNT(outage_id) AS total_outage_count
            FROM outage_history
            GROUP BY feeder_id
            """
        )
        rows = cursor.fetchall()
        conn.close()
        return {r["feeder_id"]: {"total_minutes": r["total_outage_minutes"], "count": r["total_outage_count"]} for r in rows}

    @staticmethod
    def record_outages_for_run(
        result_id: str,
        feeder_allocations: List[Dict[str, Any]],
        interval_minutes: int = 60,
    ) -> int:
        """Records outage/curtailment burden from an optimization run into outage_history."""
        conn = get_connection()
        cursor = conn.cursor()
        end_dt = datetime.now()
        reason_tag = f"OPTIMIZATION_RUN:{result_id}"
        inserted = 0

        for fa in feeder_allocations:
            req = float(fa.get("requested_mw", 0.0))
            curtailed = float(fa.get("curtailed_mw", 0.0))
            is_shed = bool(fa.get("is_shed", False))
            if not is_shed and curtailed <= 1e-6:
                continue

            if is_shed:
                duration = interval_minutes
            elif req > 0:
                duration = max(1, round(interval_minutes * min(1.0, curtailed / req)))
            else:
                duration = 0

            if duration <= 0:
                continue

            unserved_mwh = round(curtailed * (interval_minutes / 60.0), 5)
            start_dt = end_dt - timedelta(minutes=duration)
            interruption_count = 1 if is_shed else 0
            cursor.execute(
                """
                INSERT INTO outage_history
                (feeder_id, start_time, end_time, duration_minutes, reason, interruption_count, unserved_mwh)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fa["feeder_id"],
                    start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    duration,
                    reason_tag,
                    interruption_count,
                    unserved_mwh,
                ),
            )
            if unserved_mwh > 0:
                cursor.execute(
                    """
                    UPDATE villages
                    SET outage_debt_mwh = outage_debt_mwh + ?
                    WHERE village_id = (SELECT village_id FROM feeders WHERE feeder_id = ?)
                    """,
                    (unserved_mwh, fa["feeder_id"]),
                )
            inserted += 1

        conn.commit()
        conn.close()
        return inserted

    @staticmethod
    def reconcile_feeder_outage_for_run(
        result_id: str,
        feeder_id: str,
        requested_mw: float,
        curtailed_mw: float,
        is_shed: bool,
        interval_minutes: int = 60,
    ) -> None:
        """Updates outage_history and village outage_debt_mwh after an operator override."""
        conn = get_connection()
        cursor = conn.cursor()
        reason_tag = f"OPTIMIZATION_RUN:{result_id}"
        cursor.execute(
            "SELECT COALESCE(SUM(unserved_mwh), 0.0) AS prev_mwh FROM outage_history WHERE feeder_id = ? AND reason = ?",
            (feeder_id, reason_tag),
        )
        prev_row = cursor.fetchone()
        prev_mwh = float(prev_row["prev_mwh"]) if prev_row else 0.0

        cursor.execute(
            "DELETE FROM outage_history WHERE feeder_id = ? AND reason = ?",
            (feeder_id, reason_tag),
        )

        new_mwh = 0.0
        if is_shed or curtailed_mw > 1e-6:
            duration = (
                interval_minutes
                if is_shed
                else (max(1, round(interval_minutes * min(1.0, curtailed_mw / requested_mw))) if requested_mw > 0 else 0)
            )
            if duration > 0:
                new_mwh = round(curtailed_mw * (interval_minutes / 60.0), 5)
                end_dt = datetime.now()
                start_dt = end_dt - timedelta(minutes=duration)
                cursor.execute(
                    """
                    INSERT INTO outage_history
                    (feeder_id, start_time, end_time, duration_minutes, reason, interruption_count, unserved_mwh)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        feeder_id,
                        start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        duration,
                        reason_tag,
                        1 if is_shed else 0,
                        new_mwh,
                    ),
                )

        delta_mwh = new_mwh - prev_mwh
        if abs(delta_mwh) > 1e-6:
            cursor.execute(
                """
                UPDATE villages
                SET outage_debt_mwh = MAX(0.0, outage_debt_mwh + ?)
                WHERE village_id = (SELECT village_id FROM feeders WHERE feeder_id = ?)
                """,
                (delta_mwh, feeder_id),
            )

        conn.commit()
        conn.close()


class SupplyRepository:
    @staticmethod
    def get_latest() -> Dict[str, Any]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM supply_readings
            ORDER BY timestamp DESC
            LIMIT 1
            """
        )
        row = cursor.fetchone()
        conn.close()
        if not row:
            return {
                "available_supply_mw": 15.0,
                "total_demand_mw": 25.2,
                "shortage_mw": 10.2,
                "drought_index": 0.65,
                "grid_frequency_hz": 49.9,
                "timestamp": datetime.now().isoformat()
            }
        return row

    @staticmethod
    def create_reading(available_supply_mw: float, total_demand_mw: float, drought_index: float = 0.0, frequency_hz: float = 50.0) -> Dict[str, Any]:
        shortage_mw = max(0.0, total_demand_mw - available_supply_mw)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO supply_readings (available_supply_mw, total_demand_mw, shortage_mw, drought_index, grid_frequency_hz)
            VALUES (?, ?, ?, ?, ?)
            """,
            (available_supply_mw, total_demand_mw, shortage_mw, drought_index, frequency_hz)
        )
        conn.commit()
        reading_id = cursor.lastrowid
        cursor.execute("SELECT * FROM supply_readings WHERE reading_id = ?", (reading_id,))
        row = cursor.fetchone()
        conn.close()
        return row


class AllocationRepository:
    @staticmethod
    def save_run(
        result_id: str,
        available_supply_mw: float,
        total_demand_mw: float,
        shortage_mw: float,
        unserved_mw: float,
        fairness_index: float,
        critical_protected_count: int,
        critical_at_risk_count: int,
        algorithm_used: str,
        feeder_allocations: List[Dict[str, Any]],
        operator_notes: str = ""
    ) -> str:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO allocation_results 
            (result_id, available_supply_mw, total_demand_mw, shortage_mw, unserved_mw, fairness_index,
             critical_protected_count, critical_at_risk_count, approval_status, operator_notes, algorithm_used)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
            """,
            (
                result_id, available_supply_mw, total_demand_mw, shortage_mw, unserved_mw,
                fairness_index, critical_protected_count, critical_at_risk_count,
                operator_notes, algorithm_used
            )
        )

        for fa in feeder_allocations:
            cursor.execute(
                """
                INSERT INTO feeder_allocations
                (result_id, feeder_id, requested_mw, allocated_mw, curtailed_mw, is_shed, priority_score, fairness_penalty, decision_reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result_id, fa["feeder_id"], fa["requested_mw"], fa["allocated_mw"],
                    fa["curtailed_mw"], 1 if fa["is_shed"] else 0, fa["priority_score"],
                    fa.get("fairness_penalty", 0.0), fa["decision_reason"]
                )
            )

        # Log audit record
        cursor.execute(
            """
            INSERT INTO audit_logs (result_id, action, operator_name, details)
            VALUES (?, 'GENERATED', 'SYSTEM_OPTIMIZER', ?)
            """,
            (result_id, f"Generated allocation plan with shortage of {shortage_mw:.2f} MW.")
        )

        conn.commit()
        conn.close()
        return result_id

    @staticmethod
    def get_by_id(result_id: str) -> Optional[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM allocation_results WHERE result_id = ?", (result_id,))
        result = cursor.fetchone()
        if not result:
            conn.close()
            return None

        cursor.execute(
            """
            SELECT 
                fa.*, f.name AS feeder_name, f.feeder_code, f.feeder_type, f.min_supply_mw, f.is_critical,
                v.name AS village_name, v.district, v.population
            FROM feeder_allocations fa
            JOIN feeders f ON fa.feeder_id = f.feeder_id
            JOIN villages v ON f.village_id = v.village_id
            WHERE fa.result_id = ?
            ORDER BY fa.priority_score DESC
            """,
            (result_id,)
        )
        allocations = cursor.fetchall()
        result["allocations"] = allocations
        conn.close()
        return result

    @staticmethod
    def update_status(result_id: str, status: str, operator_name: str, notes: str = "") -> bool:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE allocation_results SET approval_status = ?, operator_notes = ? WHERE result_id = ?",
            (status, notes, result_id)
        )
        updated = cursor.rowcount > 0
        if not updated:
            conn.close()
            return False

        cursor.execute(
            """
            INSERT INTO audit_logs (result_id, action, operator_name, details)
            VALUES (?, ?, ?, ?)
            """,
            (result_id, status, operator_name, notes)
        )
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def override_feeder_allocation(
        result_id: str,
        feeder_id: str,
        override_mw: float,
        operator_name: str,
        reason: str,
    ) -> Tuple[str, Any]:
        """Persists a manual feeder override, validates supply & demand caps, and recomputes metrics."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM allocation_results WHERE result_id = ?", (result_id,))
        result = cursor.fetchone()
        if not result:
            conn.close()
            return "NOT_FOUND", "Optimization result not found"

        cursor.execute(
            """
            SELECT
                fa.*, f.name AS feeder_name, f.feeder_code, f.feeder_type, f.min_supply_mw, f.is_critical,
                v.name AS village_name, v.district, v.population
            FROM feeder_allocations fa
            JOIN feeders f ON fa.feeder_id = f.feeder_id
            JOIN villages v ON f.village_id = v.village_id
            WHERE fa.result_id = ?
            ORDER BY fa.priority_score DESC
            """,
            (result_id,),
        )
        allocations = cursor.fetchall()
        target = next((a for a in allocations if a["feeder_id"] == feeder_id), None)
        if not target:
            conn.close()
            return "FEEDER_NOT_FOUND", f"Feeder {feeder_id} not found in run {result_id}"

        req = float(target["requested_mw"])
        new_alloc = round(float(override_mw), 3)
        if new_alloc > req + 1e-6:
            conn.close()
            return "EXCEEDS_DEMAND", f"Override {new_alloc:.2f} MW exceeds requested demand ({req:.2f} MW)."

        available_supply = float(result["available_supply_mw"])
        other_allocated = sum(
            float(a["allocated_mw"]) for a in allocations if a["feeder_id"] != feeder_id
        )
        if other_allocated + new_alloc > available_supply + 1e-6:
            conn.close()
            return (
                "EXCEEDS_SUPPLY",
                f"Override raises total allocation to {other_allocated + new_alloc:.2f} MW, "
                f"exceeding available supply ({available_supply:.2f} MW).",
            )

        min_sup = float(target.get("min_supply_mw", 0.0))
        new_curtailed = round(max(0.0, req - new_alloc), 3)
        new_is_shed = compute_is_shed(new_alloc, req, min_sup)
        override_reason = f"Operator Override ({operator_name}): set to {new_alloc:.2f} MW. Reason: {reason}"

        cursor.execute(
            """
            UPDATE feeder_allocations
            SET allocated_mw = ?, curtailed_mw = ?, is_shed = ?, decision_reason = ?
            WHERE result_id = ? AND feeder_id = ?
            """,
            (new_alloc, new_curtailed, 1 if new_is_shed else 0, override_reason, result_id, feeder_id),
        )

        # Refresh updated allocations to recompute fairness and critical counts
        updated_allocs = []
        crit_protected = 0
        crit_at_risk = 0
        for a in allocations:
            item = dict(a)
            if item["feeder_id"] == feeder_id:
                item["allocated_mw"] = new_alloc
                item["curtailed_mw"] = new_curtailed
                item["is_shed"] = new_is_shed
                item["decision_reason"] = override_reason
            if bool(item.get("is_critical")):
                if float(item["allocated_mw"]) >= float(item.get("min_supply_mw", 0.0)) - 1e-6:
                    crit_protected += 1
                else:
                    crit_at_risk += 1
            updated_allocs.append(item)

        fairness = evaluate_fairness_metrics(updated_allocs)
        total_demand = float(result["total_demand_mw"])
        total_allocated = sum(float(a["allocated_mw"]) for a in updated_allocs)
        unserved_mw = round(max(0.0, total_demand - total_allocated), 2)
        note = f"Operator override on feeder {feeder_id}: set to {new_alloc:.2f} MW. Reason: {reason}"

        cursor.execute(
            """
            UPDATE allocation_results
            SET unserved_mw = ?, fairness_index = ?, critical_protected_count = ?,
                critical_at_risk_count = ?, approval_status = 'OVERRIDDEN', operator_notes = ?
            WHERE result_id = ?
            """,
            (unserved_mw, fairness["fairness_index"], crit_protected, crit_at_risk, note, result_id),
        )
        cursor.execute(
            """
            INSERT INTO audit_logs (result_id, action, operator_name, details)
            VALUES (?, 'OVERRIDDEN', ?, ?)
            """,
            (result_id, operator_name, note),
        )
        conn.commit()
        conn.close()

        OutageRepository.reconcile_feeder_outage_for_run(
            result_id=result_id,
            feeder_id=feeder_id,
            requested_mw=req,
            curtailed_mw=new_curtailed,
            is_shed=new_is_shed,
        )

        refreshed = AllocationRepository.get_by_id(result_id)
        return "OK", refreshed

    @staticmethod
    def get_recent(limit: int = 15) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM allocation_results
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = cursor.fetchall()
        conn.close()
        return rows


class AuditRepository:
    @staticmethod
    def get_logs(limit: int = 50) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        conn.close()
        return rows

    @staticmethod
    def log(action: str, operator_name: str, details: str, result_id: Optional[str] = None):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO audit_logs (result_id, action, operator_name, details)
            VALUES (?, ?, ?, ?)
            """,
            (result_id, action, operator_name, details)
        )
        conn.commit()
        conn.close()
