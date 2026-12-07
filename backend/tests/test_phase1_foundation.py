"""Phase 1 tests: foundation, DB models, simulated seed integrity, and health endpoints."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_db_engine
from app.models.entities import InventoryBatch, TransferProposal, TransferStatus
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.seed_service import CURRENCY, seed_database_if_empty


def test_health_endpoint(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app_name"] == "SROTIVA"
    assert payload["region"] == "asia-south1"
    assert payload["currency"] == CURRENCY
    assert payload["is_simulated_dataset"] is True
    assert payload["gemini_configured"] is False
    assert "gemini_api_key" not in payload


def test_database_health_and_seeded_counts(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/health/db")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database_connected"] is True
    assert payload["persistence_mode"] == "sqlite_local_only"
    assert payload["is_simulated_dataset"] is True

    counts = payload["counts"]
    assert counts["facilities"] >= 10
    assert counts["medicines"] >= 15
    assert counts["inventory_batches"] >= 30
    assert counts["consumption_records"] >= 900
    assert counts["transfer_proposals"] == 2
    assert counts["audit_logs"] >= 1


def test_seed_is_idempotent(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    counts_before = repo.get_entity_counts()
    inserted_again = seed_database_if_empty(db_session)
    assert inserted_again is False
    counts_after = repo.get_entity_counts()
    assert counts_before == counts_after


def test_production_blocks_sqlite_persistence() -> None:
    prod_settings = Settings(app_env="production", database_url="sqlite:///./srotiva_local.db")
    with pytest.raises(RuntimeError, match="SQLite is only permitted"):
        create_db_engine(prod_settings)


def test_simulated_labels_and_consistent_currency(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    facilities = repo.list_facilities()
    medicines = repo.list_medicines()
    batches = repo.list_batches()

    assert all(f.is_simulated is True and f.code.startswith("SIM-") for f in facilities)
    assert all(m.is_simulated is True and m.currency == CURRENCY for m in medicines)
    assert all(b.is_simulated is True and b.currency == CURRENCY for b in batches)


def test_initial_transfer_reservation_semantics(db_session: Session) -> None:
    approved = db_session.scalar(
        select(TransferProposal).where(TransferProposal.status == TransferStatus.APPROVED.value)
    )
    proposed = db_session.scalar(
        select(TransferProposal).where(TransferProposal.status == TransferStatus.PROPOSED.value)
    )
    assert approved is not None
    assert proposed is not None

    approved_batch = db_session.get(InventoryBatch, approved.source_batch_id)
    proposed_batch = db_session.get(InventoryBatch, proposed.source_batch_id)
    assert approved_batch is not None
    assert proposed_batch is not None

    # Approved transfer reserves stock without deducting quantity_on_hand
    assert approved_batch.reserved_qty == approved.proposed_qty
    assert approved_batch.available_qty == approved_batch.quantity_on_hand - approved.proposed_qty

    # Proposed transfer leaves donor batch completely untouched
    assert proposed_batch.reserved_qty == 0
    assert proposed_batch.available_qty == proposed_batch.quantity_on_hand
