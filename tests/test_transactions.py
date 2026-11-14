import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    # Fresh in-memory database for every test.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


SAMPLE = {"amount_cents": -1250, "date": "2026-11-10", "category": "Food", "description": "Lunch"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_get(client):
    created = client.post("/transactions", json=SAMPLE)
    assert created.status_code == 201
    tx_id = created.json()["id"]
    fetched = client.get(f"/transactions/{tx_id}")
    assert fetched.status_code == 200
    assert fetched.json()["category"] == "Food"


def test_update(client):
    tx_id = client.post("/transactions", json=SAMPLE).json()["id"]
    updated = client.put(f"/transactions/{tx_id}", json={**SAMPLE, "category": "Transit"})
    assert updated.json()["category"] == "Transit"


def test_delete(client):
    tx_id = client.post("/transactions", json=SAMPLE).json()["id"]
    assert client.delete(f"/transactions/{tx_id}").status_code == 204
    assert client.get(f"/transactions/{tx_id}").status_code == 404


def test_validation_rejects_empty_category(client):
    bad = client.post("/transactions", json={**SAMPLE, "category": ""})
    assert bad.status_code == 422



def test_empty_summary(client):
    assert client.get("/transactions/summary").json() == []

def test_transaction_summary_totals_per_category(client):
    client.post("/transactions", json={**SAMPLE, "amount_cents": 100, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": 250, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": -25, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": 67, "category": "steam"})
    response = client.get("/transactions/summary")
    assert response.status_code == 200
    assert response.json() == [
        {"category": "cream", "total_cents": 325}, 
        {"category": "steam", "total_cents": 67},
    ]

def test_spending_summary_totals_per_category(client):
    client.post("/transactions", json={**SAMPLE, "amount_cents": -100, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": 250, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": -360, "category": "cream"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": -67, "category": "steam"})
    client.post("/transactions", json={**SAMPLE, "amount_cents": 20, "category": "steam"})
    response = client.get("/transactions/summary/spending")
    assert response.status_code == 200
    assert response.json() == [
        {"category": "cream", "total_cents": -460}, 
        {"category": "steam", "total_cents": -67},
    ]