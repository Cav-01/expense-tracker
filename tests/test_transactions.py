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


#
# date range tests
#

def _seed_dated_transactions(client):
    items = [
        {"amount_cents": -1250, "date": "2026-11-09", "category": "Food", "description": "Burger"},
        {"amount_cents": 5000, "date": "2026-11-10", "category": "Income", "description": "Paycheck"},
        {"amount_cents": -250, "date": "2026-11-10", "category": "Steam", "description": "Game"},
        {"amount_cents": -100, "date": "2026-11-11", "category": "Clothes", "description": "Shirts"},
        {"amount_cents": -400, "date": "2026-11-13", "category": "Food", "description": "Taco"},
    ]

    for item in items:
        result = client.post("/transactions", json=item)
        assert result.status_code == 201


def test_list_transactions_with_date_range(client):
    _seed_dated_transactions(client)

    # without bounds, all transactions are returned:
    all_tx = client.get("/transactions")
    assert all_tx.status_code == 200
    assert len(all_tx.json()) == 5 

    # with start bound, transactions on and after 11/10/2026 are returned:
    from_nov10 = client.get("/transactions", params={"start": "2026-11-10"})
    assert from_nov10.status_code == 200
    assert len(from_nov10.json()) == 4
    assert [tx["date"] for tx in from_nov10.json()] == ["2026-11-13", "2026-11-11", "2026-11-10", "2026-11-10"]

    # with end bound, transactions on and before 11/10/2026 are returned:
    until_nov10 = client.get("/transactions", params={"end": "2026-11-10"})
    assert until_nov10.status_code == 200
    assert len(until_nov10.json()) == 3
    assert [tx["date"] for tx in until_nov10.json()] == ["2026-11-10", "2026-11-10", "2026-11-09"]

    # with both bounds:
    from_nov10_until_nov11 = client.get("/transactions", params={"start": "2026-11-10", "end": "2026-11-11"})
    assert from_nov10_until_nov11.status_code == 200
    assert len(from_nov10_until_nov11.json()) == 3

    # with both bounds being the same day:
    on_nov10 = client.get("/transactions", params={"start": "2026-11-10", "end": "2026-11-10"})
    assert on_nov10.status_code == 200
    assert len(on_nov10.json()) == 2


# all 3 endpoints using date range filtering raise an error when date range is invalid:
@pytest.mark.parametrize("endpoint", ["/transactions", "/transactions/summary", "/transactions/summary/spending"])
def test_invalid_date_range_returns_400(client, endpoint):
    response = client.get(endpoint, params={"start": "2026-11-13", "end": "2026-11-09"})
    assert response.status_code == 400
    assert "Invalid date range: 'start' must not be greater than 'end'" in response.json()["detail"]


def test_summary_date_range(client):
    _seed_dated_transactions(client)

    # neither bound:
    assert client.get("/transactions/summary").json() == [
        {"category": "Clothes", "total_cents": -100},
        {"category": "Food", "total_cents": -1650},
        {"category": "Income", "total_cents": 5000},
        {"category": "Steam", "total_cents": -250},
    ]

    # only "start" bound:
    assert client.get("/transactions/summary", params={"start": "2026-11-10"}).json() == [
        {"category": "Clothes", "total_cents": -100},
        {"category": "Food", "total_cents": -400},
        {"category": "Income", "total_cents": 5000},
        {"category": "Steam", "total_cents": -250},
    ]

    # only "end" bound:
    assert client.get("/transactions/summary", params={"end": "2026-11-10"}).json() == [
        {"category": "Food", "total_cents": -1250},
        {"category": "Income", "total_cents": 5000},
        {"category": "Steam", "total_cents": -250},
    ]

    # both bounds:
    assert client.get("/transactions/summary", params={"start": "2026-11-10", "end": "2026-11-10"}).json() == [
        {"category": "Income", "total_cents": 5000},
        {"category": "Steam", "total_cents": -250},
    ]


def test_spending_summary_date_range(client):
    _seed_dated_transactions(client)

    # neither bound:
    assert client.get("/transactions/summary/spending").json() == [
        {"category": "Clothes", "total_cents": -100},
        {"category": "Food", "total_cents": -1650},
        {"category": "Steam", "total_cents": -250},
    ]

    # only "start" bound:
    assert client.get("/transactions/summary/spending", params={"start": "2026-11-10"}).json() == [
        {"category": "Clothes", "total_cents": -100},
        {"category": "Food", "total_cents": -400},
        {"category": "Steam", "total_cents": -250},
    ]

    # only "end" bound:
    assert client.get("/transactions/summary/spending", params={"end": "2026-11-10"}).json() == [
        {"category": "Food", "total_cents": -1250},
        {"category": "Steam", "total_cents": -250},
    ]

    # both bounds:
    assert client.get("/transactions/summary/spending", params={"start": "2026-11-10", "end": "2026-11-10"}).json() == [
        {"category": "Steam", "total_cents": -250},
    ]