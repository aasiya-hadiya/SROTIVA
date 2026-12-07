"""Phase 3 integration tests: analytics endpoints, catalogs, and inventory adjustments."""

from fastapi.testclient import TestClient


def test_overview_and_catalog_endpoints(api_client: TestClient) -> None:
    overview_res = api_client.get("/api/v1/dashboard/overview")
    assert overview_res.status_code == 200
    overview = overview_res.json()
    assert overview["is_simulated"] is True
    assert overview["currency"] == "INR"
    assert overview["is_trained_ml_model"] is False
    assert overview["forecast_model_name"] == "moving_average_30d_baseline"
    assert overview["total_facilities"] >= 10
    assert overview["total_medicines"] >= 15
    assert overview["stockout_risk_counts"]["CRITICAL"] >= 1
    assert overview["feasible_redistribution_count"] >= 1
    assert overview["urgent_procurement_count"] >= 1

    fac_res = api_client.get("/api/v1/facilities")
    assert fac_res.status_code == 200
    assert len(fac_res.json()) >= 10

    med_res = api_client.get("/api/v1/medicines")
    assert med_res.status_code == 200
    medicines = med_res.json()
    assert len(medicines) >= 15
    assert all(m["currency"] == "INR" for m in medicines)


def test_all_analytics_endpoints_and_filters(api_client: TestClient) -> None:
    stockout_res = api_client.get("/api/v1/analytics/stockouts?risk_level=CRITICAL")
    assert stockout_res.status_code == 200
    stockouts = stockout_res.json()
    assert len(stockouts) >= 1
    assert all(s["risk_level"] == "CRITICAL" and s["is_trained_ml_model"] is False for s in stockouts)

    expiry_res = api_client.get("/api/v1/analytics/expiry?expiry_status=CRITICAL")
    assert expiry_res.status_code == 200
    expiries = expiry_res.json()
    assert len(expiries) >= 1
    assert all(e["expiry_status"] == "CRITICAL" and e["currency"] == "INR" for e in expiries)

    redist_res = api_client.get("/api/v1/analytics/redistribution")
    assert redist_res.status_code == 200
    redistributions = redist_res.json()
    assert len(redistributions) >= 1
    assert all(
        r["constraints_verified"]["donor_safety_stock_preserved"] is True
        and r["constraints_verified"]["cold_chain_compatible"] is True
        for r in redistributions
    )

    proc_res = api_client.get("/api/v1/analytics/procurement?urgency=URGENT&only_actionable=true")
    assert proc_res.status_code == 200
    procurement = proc_res.json()
    assert len(procurement) >= 1
    assert all(p["urgency"] == "URGENT" and p["recommended_order_qty"] > 0 for p in procurement)


def test_inventory_adjustments_and_reservation_guards(api_client: TestClient) -> None:
    inv_res = api_client.get("/api/v1/inventory")
    assert inv_res.status_code == 200
    batches = inv_res.json()
    assert len(batches) >= 30

    reserved_batch = next(b for b in batches if b["reserved_qty"] > 0)
    expired_batch = next(b for b in batches if b["expiry_status"] == "EXPIRED" and b["quantity_on_hand"] > 0)
    healthy_batch = next(
        b for b in batches if b["expiry_status"] == "HEALTHY" and b["available_qty"] >= 50
    )

    # Cannot consume into reserved stock
    over_consume = api_client.post(
        "/api/v1/inventory/adjust",
        json={
            "batch_id": reserved_batch["id"],
            "action": "CONSUME",
            "quantity": reserved_batch["available_qty"] + 1,
            "actor_name": "Test Pharmacist",
            "reason": "Testing reservation guard",
        },
    )
    assert over_consume.status_code == 409

    # Valid CONSUME & RESTOCK
    consume_res = api_client.post(
        "/api/v1/inventory/adjust",
        json={
            "batch_id": healthy_batch["id"],
            "action": "CONSUME",
            "quantity": 10,
            "actor_name": "Test Pharmacist",
            "reason": "Simulated ward dispensing",
        },
    )
    assert consume_res.status_code == 200
    assert consume_res.json()["new_quantity_on_hand"] == healthy_batch["quantity_on_hand"] - 10

    restock_res = api_client.post(
        "/api/v1/inventory/adjust",
        json={
            "batch_id": healthy_batch["id"],
            "action": "RESTOCK",
            "quantity": 25,
            "actor_name": "Test Manager",
            "reason": "Simulated local replenishment",
        },
    )
    assert restock_res.status_code == 200
    assert restock_res.json()["new_quantity_on_hand"] == healthy_batch["quantity_on_hand"] + 15

    # DISPOSE_EXPIRED works on expired batch and fails on healthy batch
    bad_dispose = api_client.post(
        "/api/v1/inventory/adjust",
        json={
            "batch_id": healthy_batch["id"],
            "action": "DISPOSE_EXPIRED",
            "quantity": 0,
            "actor_name": "Test Pharmacist",
            "reason": "Should fail on unexpired batch",
        },
    )
    assert bad_dispose.status_code == 409

    dispose_res = api_client.post(
        "/api/v1/inventory/adjust",
        json={
            "batch_id": expired_batch["id"],
            "action": "DISPOSE_EXPIRED",
            "quantity": 0,
            "actor_name": "Test Pharmacist",
            "reason": "Quarantined and disposed expired simulated stock",
        },
    )
    assert dispose_res.status_code == 200
    assert dispose_res.json()["new_quantity_on_hand"] == 0

    audit_res = api_client.get("/api/v1/audit?action_type=INVENTORY_ADJUSTED")
    assert audit_res.status_code == 200
    assert len(audit_res.json()) >= 3
