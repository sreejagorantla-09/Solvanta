from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router
from app.api.portals import router as portals
from app.api.evaluation import router as evaluation
from app.api.auth import router as auth_router
from app.api.tickets import router as ticket_router
from app.api.ingestion import router as ingestion_router
from app.api.sanitization import router as privacy_router
from app.api.knowledge import router as knowledge_router
from app.api.embeddings import router as embedding_router
from app.api.retrieval import router as retrieval_router
from app.api.triage import router as triage_router
from app.api.suggestions import router as suggestion_router
from app.core.config import FRONTEND_ORIGIN
from app.core.limits import RequestWindow

app = FastAPI(title="Solvanta API")
requests = RequestWindow()


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Validation errors can contain an entire submitted conversation.
    return JSONResponse(status_code=422, content={"detail": "Check the submitted fields and try again."})


@app.middleware("http")
async def private_responses(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    delay = requests.retry_after(request.client.host if request.client else "unknown")
    if delay:
        response = JSONResponse({"detail": "Too many requests. Try again shortly."},
                                status_code=429, headers={"Retry-After": str(delay)})
    else:
        response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization"],
)
app.include_router(router, prefix="/api/v1")
app.include_router(portals, prefix="/api/v1")
app.include_router(evaluation, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(ticket_router, prefix="/api/v1")
app.include_router(ingestion_router, prefix="/api/v1")
app.include_router(privacy_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")
app.include_router(embedding_router, prefix="/api/v1")
app.include_router(retrieval_router, prefix="/api/v1")
app.include_router(triage_router, prefix="/api/v1")
app.include_router(suggestion_router, prefix="/api/v1")
