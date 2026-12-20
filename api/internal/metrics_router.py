from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ai.llm.observability.metrics import MetricsCollector
from api.auth.security import get_current_user
from infrastructure.db.database import get_db
from infrastructure.db.models.metrics_model import MetricsModel

router = APIRouter(prefix="/internal", tags=["Interno"])


@router.get("/metrics")
def get_metrics(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """
    Snapshot de métricas del proceso + últimas muestras persistidas.

    Nota: cualquier usuario autenticado puede consultarlo. Cuando existan roles,
    restringir a admin/devops.
    """
    snapshot = MetricsCollector.instance().get_snapshot()
    recent = (
        db.query(MetricsModel)
        .order_by(MetricsModel.timestamp.desc())
        .limit(20)
        .all()
    )

    return {
        "status": "ok",
        "service": "oraculum-ai-core",
        "requested_by": current_user,
        "metrics": snapshot,
        "recent": [
            {
                "timestamp": item.timestamp,
                "cpu_usage": item.cpu_usage,
                "ram_usage": item.ram_usage,
                "active_requests": item.active_requests,
                "error_count": item.error_count,
            }
            for item in recent
        ],
    }
