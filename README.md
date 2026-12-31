# Expense Tracker

A REST API for tracking personal expenses and transactions,
built with Python, FastAPI, SQLAlchemy 2.0, Pydantic v2 and SQLite.

## Features:
- Create, read, update, and delete transactions
- Transaction and spending summaries by category
- Date-range filtering
- Money represented in integer cents to avoid floating-point errors

## Live demo: https://expense-tracker-box9.onrender.com/docs
***Do <u>not</u> enter real data. This demo is currently without authentication.***

### Run locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Run tests:

```bash
pytest
```

## API: http://127.0.0.1:8000/docs

| Method | Path | Description |
| :--- | :--- | :--- |
| POST | /transactions | Create a Transaction |
| GET | /transactions | List Transactions |
| GET | /transactions/summary | Get Totals by Category |
| GET | /transactions/summary/spending | Get Spending Totals by Category |
| GET | /transactions/{tx_id} | Get a Transaction |
| PUT | /transactions/{tx_id} | Update a Transaction |
| DELETE | /transactions/{tx_id} | Delete a Transaction |
| GET | /health | Health Check |

The list and summary endpoints accept optional start and end dates.