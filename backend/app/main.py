from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Autoservice Staff Control API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "backend"}


@app.get("/api/v1/dashboard/summary")
def dashboard_summary() -> dict:
    return {
        "employees_total": 0,
        "work_orders_open": 0,
        "work_items_in_progress": 0,
        "overdue_items": 0,
    }
