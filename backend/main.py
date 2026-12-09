from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from auth import auth_router
from agents import ai_router, get_db

app = FastAPI(title="BranchIQ Agentic AI API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(ai_router)


@app.get("/")
def root():
    return {"status": "online", "service": "BranchIQ Agentic AI Backend (Milestone 2)", "docs": "/docs"}


@app.get("/api/v1/health")
def health_check():
    return {"status": "online", "db_connected": get_db() is not None}


@app.get("/api/v1/branches")
def list_branches():
    db = get_db()
    return db.table("branches").select("*").execute().data if db else []
