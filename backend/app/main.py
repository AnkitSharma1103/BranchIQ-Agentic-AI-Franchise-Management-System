from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError

from .config import settings
from .db import engine
from .routers import ai, attendance, auth, branches, dashboard, extras, records

log = logging.getLogger("branch_iq")
app = FastAPI(title="Branch_IQ API", version="0.1.0")


# Added BEFORE the CORS middleware so it sits inside it: an unexpected server error is turned into a JSON reply that still
# carries CORS headers. Without this, the browser hides the real problem behind a generic "Network Error".
@app.middleware("http")
async def catch_errors(request: Request, call_next):
    try:
        return await call_next(request)
    except (OperationalError, ProgrammingError) as e:
        log.exception("database error")
        hint = "The database is not ready. Run `alembic upgrade head` in the backend folder, then restart."
        if isinstance(e, OperationalError):
            hint = "Cannot connect to the database. Check DATABASE_URL in backend/.env and that PostgreSQL is running."
        return JSONResponse({"message": hint}, status_code=503)
    except Exception:  # noqa: BLE001
        log.exception("unhandled error")
        return JSONResponse({"message": "Something went wrong on the server. Check the backend logs."}, status_code=500)


app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   # any localhost / 127.0.0.1 port is allowed for local development (Vite may pick 5174, 3000...)
                   allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$",
                   allow_methods=["*"], allow_headers=["*"], allow_credentials=True)


@app.exception_handler(HTTPException)
async def http_err(_: Request, e: HTTPException):
    return JSONResponse({"message": e.detail}, status_code=e.status_code)


@app.exception_handler(RequestValidationError)
async def val_err(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = ".".join(str(x) for x in first["loc"][1:]) or "request"
    return JSONResponse({"message": f"{field}: {first['msg']}"}, status_code=400)


@app.get("/health")
def health():
    with engine.connect() as c:
        c.execute(text("select 1"))
    return {"status": "ok", "database": "connected"}


P = "/api/v1"
for r in (auth.router, branches.router, records.router, dashboard.router, ai.router, extras.router, attendance.router):
    app.include_router(r, prefix=P)
