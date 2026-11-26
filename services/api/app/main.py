import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .catalog_routes import router as catalog_routes
from .catalog_outreach_routes import router as catalog_outreach_routes
from .opportunity_routes import router as opportunity_routes
from .trade_official import router as trade_routes
from .auth import router as auth
from .companies import router as companies
from .db import engine
from .search_jobs import router as search_jobs
from .candidate_routes import router as candidate_routes
from .analysis_routes import router as analysis_routes
from .workbench_routes import router as workbench_routes
from .candidate_import_routes import router as candidate_import_routes
from .contact_routes import router as contact_routes
from .outreach_routes import router as outreach_routes
from .followup_routes import router as followup_routes
from .mail_routes import router as mail_routes
from .saas_routes import router as saas_routes
from .fetch_routes import router as fetch_routes
from .open_reference_routes import router as open_reference_routes
from .template_routes import router as template_routes
from .autonomous_routes import router as autonomous_routes
from .catalog_analysis_routes import router as catalog_analysis_routes

PREFIX = "/api/v1"
logger = logging.getLogger(__name__)
app = FastAPI(
    title="GlobalLead AI",
    version="0.1.0",
    docs_url=f"{PREFIX}/docs",
    redoc_url=None,
    openapi_url=f"{PREFIX}/openapi.json",
    swagger_ui_oauth2_redirect_url=None,
)
app.include_router(open_reference_routes, prefix=PREFIX)
app.include_router(template_routes, prefix=PREFIX)
app.include_router(autonomous_routes, prefix=PREFIX)
app.include_router(auth, prefix=PREFIX)
app.include_router(companies, prefix=PREFIX)
app.include_router(catalog_routes, prefix=PREFIX)
app.include_router(catalog_analysis_routes, prefix=PREFIX)
app.include_router(catalog_outreach_routes, prefix=PREFIX)
app.include_router(opportunity_routes, prefix=PREFIX)
app.include_router(trade_routes, prefix=PREFIX)
app.include_router(search_jobs, prefix=PREFIX)
app.include_router(candidate_routes, prefix=PREFIX)
app.include_router(analysis_routes, prefix=PREFIX)
app.include_router(workbench_routes, prefix=PREFIX)
app.include_router(candidate_import_routes, prefix=PREFIX)
app.include_router(contact_routes, prefix=PREFIX)
app.include_router(outreach_routes, prefix=PREFIX)
app.include_router(followup_routes, prefix=PREFIX)
app.include_router(mail_routes, prefix=PREFIX)
app.include_router(saas_routes, prefix=PREFIX)
app.include_router(fetch_routes, prefix=PREFIX)


@app.middleware("http")
async def disable_caching(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, error: RequestValidationError):
    issues = [{"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
              for item in error.errors()]
    return JSONResponse({"detail": "输入校验失败", "issues": issues}, status_code=422)


@app.exception_handler(SQLAlchemyError)
async def database_error(_request: Request, error: SQLAlchemyError):
    logger.error("Database request failed (%s)", type(error).__name__)
    return JSONResponse({"detail": "数据库操作失败，请重试"}, status_code=500)


@app.get(f"{PREFIX}/health", tags=["Operations"])
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable", "database": "unavailable"}, status_code=503)
    return {"status": "ok", "database": "ok"}
