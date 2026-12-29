"""Only administrators can read aggregates or import a completed local experiment."""
import json
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.portals import private
from app.repositories.tickets import Tickets
from app.services.auth import require_admin

REPORT = Path(__file__).resolve().parents[3] / "data/evaluation/benchmark/report.json"
router = APIRouter(prefix="/admin/reports", tags=["Reporting"],
                   dependencies=[Depends(require_admin), Depends(private)])


async def run(credentials, op, **kwargs):
    try:
        return await Tickets(credentials.credentials).request(
            "rpc/evaluation_admin", payload={"op": op, **kwargs})
    except HTTPException as exc:
        if exc.status_code == 503 and "Phase 3" in exc.detail:
            raise HTTPException(503, "Apply the Phase 13 evaluation migration first.") from None
        raise


@router.get("/analytics")
async def analytics(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await run(credentials, "analytics")


@router.get("/history")
async def history(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await run(credentials, "history")


def local_report():
    try:
        report = json.loads(REPORT.read_text(encoding="utf8"))
        if report["version"] == "benchmark-1" and len(report["cases"]) == 100:
            return report
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise HTTPException(404, "Run the local benchmark before importing results.")


@router.get("/local")
def latest():
    return local_report()


@router.post("/import")
async def save(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await run(credentials, "save", report=local_report())


@router.get("/runs/{run_id}")
async def load(run_id: UUID, credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    report = await run(credentials, "load", run_id=str(run_id))
    if not report:
        raise HTTPException(404, "Run not found.")
    return report
