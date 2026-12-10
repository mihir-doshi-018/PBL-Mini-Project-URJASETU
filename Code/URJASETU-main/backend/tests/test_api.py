def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_feeders(client):
    response = client.get("/api/feeders")
    assert response.status_code == 200
    feeders = response.json()
    assert isinstance(feeders, list)
    assert len(feeders) == 20
    assert "priority_score" in feeders[0]
    assert 0.0 <= feeders[0]["priority_score"] <= 1.0


def test_supply_summary(client):
    response = client.get("/api/supply/summary")
    assert response.status_code == 200
    data = response.json()
    assert "available_supply_mw" in data
    assert "total_demand_mw" in data
    assert "shortage_mw" in data


def test_run_optimization(client):
    payload = {
        "available_supply_mw": 14.0,
        "criticality_weight": 0.5,
        "fairness_weight": 0.3,
        "essential_demand_weight": 0.2,
        "strict_critical_protection": True,
        "algorithm": "SCIPY_HIGHS",
    }
    response = client.post("/api/optimization/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "allocations" in data
    assert len(data["allocations"]) == 20
    assert data["critical_protected_count"] >= 1
    assert "gini_inequity" in data
    total_allocated = sum(a["allocated_mw"] for a in data["allocations"])
    assert total_allocated <= 14.0 + 1e-6


def test_compare_optimization(client):
    payload = {
        "available_supply_mw": 15.0,
        "criticality_weight": 0.5,
        "fairness_weight": 0.3,
        "essential_demand_weight": 0.2,
        "strict_critical_protection": True,
    }
    response = client.post("/api/optimization/compare", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "optimized" in data
    assert "baseline" in data
    assert "comparison_summary" in data


def test_outage_history_updates_after_run(client):
    before = client.get("/api/history/outages?limit=200").json()
    assert len(before) == 0

    run_res = client.post("/api/optimization/run", json={"available_supply_mw": 12.0})
    assert run_res.status_code == 200
    result_id = run_res.json()["result_id"]

    after = client.get("/api/history/outages?limit=200").json()
    assert len(after) > 0
    assert all(f"OPTIMIZATION_RUN:{result_id}" == row["reason"] for row in after)

    feeders = client.get("/api/feeders").json()
    assert any(f["historical_minutes"] > 0 for f in feeders)


def test_approve_nonexistent_allocation_returns_404_without_audit_log(client):
    resp = client.post(
        "/api/allocations/OPT_DOES_NOT_EXIST/approve",
        json={"operator_name": "Tester", "notes": "Approve missing"},
    )
    assert resp.status_code == 404

    logs = client.get("/api/history/audit?limit=50").json()
    assert not any(log["result_id"] == "OPT_DOES_NOT_EXIST" for log in logs)


def test_override_allocation_persists_and_recomputes_metrics(client):
    run_res = client.post("/api/optimization/run", json={"available_supply_mw": 14.0}).json()
    result_id = run_res["result_id"]

    # Pick a feeder with positive allocation and reduce it (guaranteed within supply cap)
    target = next(a for a in run_res["allocations"] if not a["is_critical"] and a["allocated_mw"] >= 0.5)
    new_mw = round(target["allocated_mw"] - 0.3, 2)

    override_resp = client.post(
        f"/api/allocations/{result_id}/override",
        json={
            "operator_name": "Chief Dispatcher",
            "feeder_id": target["feeder_id"],
            "override_mw": new_mw,
            "reason": "Line maintenance partial derating",
        },
    )
    assert override_resp.status_code == 200
    body = override_resp.json()
    assert body["status"] == "OVERRIDDEN"

    fetched = client.get(f"/api/optimization/{result_id}").json()
    assert fetched["approval_status"] == "OVERRIDDEN"
    updated_item = next(a for a in fetched["allocations"] if a["feeder_id"] == target["feeder_id"])
    assert updated_item["allocated_mw"] == new_mw
    assert "Operator Override" in updated_item["decision_reason"]

    # Attempting to exceed available supply must return 400
    shed_feeder = next(a for a in fetched["allocations"] if a["allocated_mw"] == 0.0 and a["requested_mw"] >= 1.0)
    excess_resp = client.post(
        f"/api/allocations/{result_id}/override",
        json={
            "operator_name": "Chief Dispatcher",
            "feeder_id": shed_feeder["feeder_id"],
            "override_mw": shed_feeder["requested_mw"],
            "reason": "Testing supply cap enforcement",
        },
    )
    assert excess_resp.status_code == 400


def test_negative_supply_rejected(client):
    resp = client.post("/api/optimization/run", json={"available_supply_mw": -5.0})
    assert resp.status_code == 422


def test_horizon_optimization_endpoint(client):
    resp = client.post(
        "/api/optimization/horizon",
        json={
            "supply_forecast_mw": [16.0, 14.0, 15.0],
            "supply_uncertainty_mw": [0.5, 0.5, 0.5],
            "robustness_gamma": 1.0,
            "start_hour": 6,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["algorithm_used"] == "SCIPY_HIGHS_ROLLING_MILP"
    assert data["horizon_slots"] == 3
    assert len(data["slots"]) == 3
