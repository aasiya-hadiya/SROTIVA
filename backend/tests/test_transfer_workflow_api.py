"""Phase 3 integration tests: multi-stage transfer lifecycle, guards, and concurrency safety."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_session_factory, init_db, reset_db_engine
from app.main import create_app
from app.services.seed_service import seed_database_if_empty


def _find_batch(client: TestClient, batch_id: int) -> dict:
    batches = client.get("/api/v1/inventory").json()
    return next(b for b in batches if b["id"] == batch_id)


def test_full_transfer_lifecycle_propose_approve_dispatch_receive(api_client: TestClient) -> None:
    recs = api_client.get("/api/v1/analytics/redistribution").json()
    assert len(recs) >= 1
    top = recs[0]

    donor_before = _find_batch(api_client, top["source_batch_id"])
    recip_inv_before = sum(
        b["quantity_on_hand"]
        for b in api_client.get(
            f"/api/v1/inventory?facility_id={top['destination_facility_id']}&medicine_id={top['medicine_id']}"
        ).json()
    )

    # 1. PROPOSE -> MUST NOT modify inventory or reserve stock
    propose_res = api_client.post(
        "/api/v1/transfers/propose",
        json={
            "source_facility_id": top["source_facility_id"],
            "destination_facility_id": top["destination_facility_id"],
            "medicine_id": top["medicine_id"],
            "source_batch_id": top["source_batch_id"],
            "proposed_qty": top["feasible_qty"],
            "created_by": "Dr. Meera Joshi",
            "estimated_transit_hours": top["estimated_transit_hours"],
            "reason": "Last-mile shortage mitigation",
        },
    )
    assert propose_res.status_code == 201
    proposal = propose_res.json()
    assert proposal["status"] == "PROPOSED"
    assert proposal["is_simulated"] is True

    donor_after_propose = _find_batch(api_client, top["source_batch_id"])
    assert donor_after_propose["quantity_on_hand"] == donor_before["quantity_on_hand"]
    assert donor_after_propose["reserved_qty"] == donor_before["reserved_qty"]

    # Cannot dispatch or receive before approval
    assert (
        api_client.post(
            f"/api/v1/transfers/{proposal['id']}/dispatch",
            json={"actor_name": "Depot Staff"},
        ).status_code
        == 409
    )

    # 2. APPROVE -> reserves stock without deducting quantity_on_hand
    approve_res = api_client.post(
        f"/api/v1/transfers/{proposal['id']}/approve",
        json={
            "actor_name": "Chief Pharmacist",
            "decision_note": "Verified safety stock.",
        },
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "APPROVED"

    # Duplicate approval blocked
    dup_approve = api_client.post(
        f"/api/v1/transfers/{proposal['id']}/approve",
        json={"actor_name": "Chief Pharmacist"},
    )
    assert dup_approve.status_code == 409

    donor_after_approve = _find_batch(api_client, top["source_batch_id"])
    assert donor_after_approve["quantity_on_hand"] == donor_before["quantity_on_hand"]
    assert donor_after_approve["reserved_qty"] == donor_before["reserved_qty"] + top["feasible_qty"]

    # 3. DISPATCH -> deducts donor on_hand and clears reservation
    dispatch_res = api_client.post(
        f"/api/v1/transfers/{proposal['id']}/dispatch",
        json={"actor_name": "Depot Dispatcher"},
    )
    assert dispatch_res.status_code == 200
    assert dispatch_res.json()["status"] == "DISPATCHED"

    # Duplicate dispatch blocked
    assert (
        api_client.post(
            f"/api/v1/transfers/{proposal['id']}/dispatch",
            json={"actor_name": "Depot Dispatcher"},
        ).status_code
        == 409
    )

    donor_after_dispatch = _find_batch(api_client, top["source_batch_id"])
    assert (
        donor_after_dispatch["quantity_on_hand"]
        == donor_before["quantity_on_hand"] - top["feasible_qty"]
    )
    assert donor_after_dispatch["reserved_qty"] == donor_before["reserved_qty"]

    # 4. RECEIVE -> credits recipient inventory
    receive_res = api_client.post(
        f"/api/v1/transfers/{proposal['id']}/receive",
        json={"actor_name": "Receiving PHC Nurse"},
    )
    assert receive_res.status_code == 200
    received_payload = receive_res.json()
    assert received_payload["status"] == "RECEIVED"
    assert received_payload["destination_batch_id"] is not None

    # Duplicate receipt blocked
    assert (
        api_client.post(
            f"/api/v1/transfers/{proposal['id']}/receive",
            json={"actor_name": "Receiving PHC Nurse"},
        ).status_code
        == 409
    )

    recip_inv_after = sum(
        b["quantity_on_hand"]
        for b in api_client.get(
            f"/api/v1/inventory?facility_id={top['destination_facility_id']}&medicine_id={top['medicine_id']}"
        ).json()
    )
    assert recip_inv_after == recip_inv_before + top["feasible_qty"]

    # Audit trail recorded all 4 stages
    audit_actions = [
        entry["action_type"]
        for entry in api_client.get("/api/v1/audit?entity_type=TRANSFER_PROPOSAL").json()
        if entry["entity_id"] == proposal["proposal_code"]
    ]
    assert {
        "TRANSFER_PROPOSED",
        "TRANSFER_APPROVED",
        "TRANSFER_DISPATCHED",
        "TRANSFER_RECEIVED",
    }.issubset(set(audit_actions))


def test_reject_approved_transfer_releases_reservation_and_safety_stock_guard(
    api_client: TestClient,
) -> None:
    # Seeded SIM-TRF-0002 starts APPROVED with 50 reserved units on Mumbai Oxytocin batch
    transfers = api_client.get("/api/v1/transfers?status=APPROVED").json()
    approved = transfers[0]
    batch_before = _find_batch(api_client, approved["source_batch_id"])
    assert batch_before["reserved_qty"] >= approved["proposed_qty"]

    reject_res = api_client.post(
        f"/api/v1/transfers/{approved['id']}/reject",
        json={
            "actor_name": "Regional Coordinator",
            "decision_note": "Route cancelled due to road block.",
        },
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "REJECTED"

    batch_after = _find_batch(api_client, approved["source_batch_id"])
    assert batch_after["reserved_qty"] == batch_before["reserved_qty"] - approved["proposed_qty"]
    assert batch_after["available_qty"] == batch_before["available_qty"] + approved["proposed_qty"]

    # Safety-stock protection at approval time: propose a valid transfer, then deplete donor
    # so approving it would breach safety stock -> approval must fail with 409.
    recs = api_client.get("/api/v1/analytics/redistribution").json()
    rec = recs[0]
    qty = min(20, rec["feasible_qty"])
    prop = api_client.post(
        "/api/v1/transfers/propose",
        json={
            "source_facility_id": rec["source_facility_id"],
            "destination_facility_id": rec["destination_facility_id"],
            "medicine_id": rec["medicine_id"],
            "source_batch_id": rec["source_batch_id"],
            "proposed_qty": qty,
            "created_by": "Planner",
        },
    ).json()

    # Deplete donor facility batches so source batch still has >= qty available,
    # yet total donor available minus qty falls strictly below donor_safety_stock -> 409!
    donor_batches = api_client.get(
        f"/api/v1/inventory?facility_id={rec['source_facility_id']}&medicine_id={rec['medicine_id']}"
    ).json()
    for b in donor_batches:
        target_qty = (
            b["reserved_qty"] + max(qty, rec["donor_safety_stock"])
            if b["id"] == rec["source_batch_id"]
            else b["reserved_qty"]
        )
        api_client.post(
            "/api/v1/inventory/adjust",
            json={
                "batch_id": b["id"],
                "action": "CORRECTION",
                "quantity": target_qty,
                "actor_name": "Auditor",
                "reason": "Simulated sudden consumption/loss before approval",
            },
        )

    blocked = api_client.post(
        f"/api/v1/transfers/{prop['id']}/approve",
        json={"actor_name": "Chief Pharmacist"},
    )
    assert blocked.status_code == 409
    # Proposal remains PROPOSED and no reservation occurred
    still_proposed = next(
        t for t in api_client.get("/api/v1/transfers").json() if t["id"] == prop["id"]
    )
    assert still_proposed["status"] == "PROPOSED"


def test_concurrent_approvals_prevent_over_allocation(tmp_path: Path, monkeypatch) -> None:
    """Two concurrent approvals drawing from the same donor surplus must never over-reserve."""
    db_file = tmp_path / "concurrent_transfers.db"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    reset_db_engine()

    init_db()
    with get_session_factory()() as db:
        seed_database_if_empty(db)

    app = create_app()
    with TestClient(app) as client:
        recs = client.get("/api/v1/analytics/redistribution").json()
        rec = recs[0]
        # Each proposal requests 60% of the donor's feasible surplus -> at most ONE can be approved
        # without breaching safety stock / available stock!
        each_qty = max(10, int(rec["feasible_qty"] * 0.65))
        if each_qty > rec["donor_available_before"] - rec["donor_safety_stock"]:
            each_qty = rec["donor_available_before"] - rec["donor_safety_stock"]

        p1 = client.post(
            "/api/v1/transfers/propose",
            json={
                "source_facility_id": rec["source_facility_id"],
                "destination_facility_id": rec["destination_facility_id"],
                "medicine_id": rec["medicine_id"],
                "source_batch_id": rec["source_batch_id"],
                "proposed_qty": each_qty,
                "created_by": "Coordinator A",
            },
        ).json()
        p2 = client.post(
            "/api/v1/transfers/propose",
            json={
                "source_facility_id": rec["source_facility_id"],
                "destination_facility_id": rec["destination_facility_id"],
                "medicine_id": rec["medicine_id"],
                "source_batch_id": rec["source_batch_id"],
                "proposed_qty": each_qty,
                "created_by": "Coordinator B",
            },
        ).json()

        def _approve(pid: int) -> int:
            with TestClient(app) as c:
                res = c.post(
                    f"/api/v1/transfers/{pid}/approve",
                    json={"actor_name": f"Reviewer-{pid}"},
                )
                return res.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(list(pool.map(_approve, [p1["id"], p2["id"]])))

        assert statuses == [200, 409]
        batch_after = _find_batch(client, rec["source_batch_id"])
        assert batch_after["available_qty"] >= 0

    reset_db_engine()
    get_settings.cache_clear()
