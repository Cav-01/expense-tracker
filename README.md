# Expense Tracker

An expense tracker built with FastAPI and SQLAlchemy


Run locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000/docs


Run tests:

```bash
pytest
```