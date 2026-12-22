from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ai.llm.observability.metrics import MetricsCollector
from api.auth.security import get_current_user
from infrastructure.config import settings
from infrastructure.db.database import get_db
from infrastructure.db.models.metrics_model import MetricsModel

router = APIRouter(prefix="/internal", tags=["Interno"])


def require_admin(current_user: str = Depends(get_current_user)) -> str:
    """Restringe el acceso a los usuarios listados en ORACULUM_ADMIN_USERS."""
    admins = {user.strip().lower() for user in settings.ADMIN_USERS}
    if current_user.strip().lower() not in admins:
        raise HTTPException(
            status_code=403, detail="Acceso restringido a administradores."
        )
    return current_user


@router.get("/metrics")
def get_metrics(
    db: Session = Depends(get_db),
    current_user: str = Depends(require_admin),
):
    """
    Snapshot de métricas del proceso + últimas muestras persistidas.

    Solo accesible a administradores configurados en ORACULUM_ADMIN_USERS.
    Si la lista está vacía, el endpoint queda deshabilitado (403).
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
